from datetime import datetime
from itertools import batched

from django.utils import timezone

from application.commons.services.functions import clip_fields
from application.crypto_assets.models import (
    Crypto_Asset,
    Crypto_Asset_Component_Relation,
)
from application.crypto_assets.services.crypto_asset import get_identity_hash
from application.import_observations.models import Vulnerability_Check
from application.licenses.models import License_Component

BULK_BATCH_SIZE = 100
UPDATE_BATCH_SIZE = 1000

# Fields that can change without changing the identity of a crypto asset
UPDATE_FIELDS = (
    "asset_type",
    "material_type",
    "primitive",
    "algorithm_family",
    "nist_quantum_security_level",
    "crypto_properties",
    "algorithm",
    "key_size",
    "not_valid_after",
    "locations",
)


def process_crypto_assets(
    crypto_assets: list[Crypto_Asset], vulnerability_check: Vulnerability_Check
) -> tuple[int, int, int]:
    now = timezone.now()

    existing_assets: dict[str, Crypto_Asset] = {
        existing_asset.identity_hash: existing_asset
        for existing_asset in Crypto_Asset.objects.filter(
            product=vulnerability_check.product,
            branch=vulnerability_check.branch,
            origin_service=vulnerability_check.service,
            upload_filename=vulnerability_check.filename,
        )
    }

    assets_new: list[Crypto_Asset] = []
    assets_changed: list[Crypto_Asset] = []
    unchanged_asset_ids: list[int] = []

    for imported_asset in _get_unique_assets(crypto_assets).values():
        existing_asset = existing_assets.pop(imported_asset.identity_hash, None)
        if existing_asset:
            if _update_existing_asset(existing_asset, imported_asset, now):
                assets_changed.append(existing_asset)
            else:
                unchanged_asset_ids.append(existing_asset.pk)
        else:
            imported_asset.product = vulnerability_check.product
            imported_asset.branch = vulnerability_check.branch
            imported_asset.origin_service = vulnerability_check.service
            imported_asset.upload_filename = vulnerability_check.filename
            imported_asset.import_last_seen = now
            imported_asset.last_change = now
            assets_new.append(imported_asset)

    for batch in batched(unchanged_asset_ids, UPDATE_BATCH_SIZE):
        Crypto_Asset.objects.filter(pk__in=batch).update(import_last_seen=now)
    Crypto_Asset.objects.bulk_update(
        assets_changed, list(UPDATE_FIELDS) + ["import_last_seen", "last_change"], BULK_BATCH_SIZE
    )
    Crypto_Asset.objects.bulk_create(assets_new, BULK_BATCH_SIZE)

    # Assets that have not been found in the import are deleted, their relations are deleted by cascade
    Crypto_Asset.objects.filter(pk__in=[existing_asset.pk for existing_asset in existing_assets.values()]).delete()

    asset_ids = _sync_relations(crypto_assets, vulnerability_check)
    _sync_component_relations(crypto_assets, asset_ids, vulnerability_check)

    # Like for license components, every asset found again counts as updated, even if nothing has changed
    numbers = (len(assets_new), len(assets_changed) + len(unchanged_asset_ids), len(existing_assets))
    (
        vulnerability_check.last_import_crypto_assets_new,
        vulnerability_check.last_import_crypto_assets_updated,
        vulnerability_check.last_import_crypto_assets_deleted,
    ) = (
        (None, None, None) if numbers == (0, 0, 0) else numbers
    )
    vulnerability_check.save()

    return numbers


def _get_unique_assets(crypto_assets: list[Crypto_Asset]) -> dict[str, Crypto_Asset]:
    unique_assets: dict[str, Crypto_Asset] = {}

    for crypto_asset in crypto_assets:
        clip_fields("crypto_assets", "Crypto_Asset", crypto_asset)
        crypto_asset.identity_hash = get_identity_hash(crypto_asset)
        unique_asset = unique_assets.setdefault(crypto_asset.identity_hash, crypto_asset)
        if unique_asset is not crypto_asset:
            # The same asset has been found in another place
            locations = set(unique_asset.locations.splitlines()) | set(crypto_asset.locations.splitlines())
            unique_asset.locations = "\n".join(sorted(locations))

    return unique_assets


def _sync_relations(crypto_assets: list[Crypto_Asset], vulnerability_check: Vulnerability_Check) -> dict[str, int]:
    # Duplicates have the same identity_hash, so their relations are combined.
    # The ids are read from the database, because bulk_create doesn't set them for all databases
    asset_ids: dict[str, int] = dict(
        Crypto_Asset.objects.filter(
            product=vulnerability_check.product,
            branch=vulnerability_check.branch,
            origin_service=vulnerability_check.service,
            upload_filename=vulnerability_check.filename,
        ).values_list("identity_hash", "pk")
    )

    wanted_relations: set[tuple[int, int]] = set()
    for crypto_asset in crypto_assets:
        from_id = asset_ids.get(crypto_asset.identity_hash)
        for related_asset in crypto_asset.unsaved_related_assets:
            to_id = asset_ids.get(related_asset.identity_hash)
            if from_id and to_id and from_id != to_id:
                wanted_relations.add((from_id, to_id))

    Relation = Crypto_Asset.related_assets.through
    existing_relations = {
        (relation.from_crypto_asset_id, relation.to_crypto_asset_id): relation.pk
        for relation in Relation.objects.filter(from_crypto_asset_id__in=asset_ids.values())
    }

    obsolete_relation_ids = [pk for pair, pk in existing_relations.items() if pair not in wanted_relations]
    for batch in batched(obsolete_relation_ids, UPDATE_BATCH_SIZE):
        Relation.objects.filter(pk__in=batch).delete()

    Relation.objects.bulk_create(
        [
            Relation(from_crypto_asset_id=from_id, to_crypto_asset_id=to_id)
            for from_id, to_id in wanted_relations
            if (from_id, to_id) not in existing_relations
        ],
        BULK_BATCH_SIZE,
    )

    return asset_ids


def _sync_component_relations(
    crypto_assets: list[Crypto_Asset], asset_ids: dict[str, int], vulnerability_check: Vulnerability_Check
) -> None:
    # process_license_components has run before on the parser's License_Component objects and has set their
    # identity_hash, so they can be matched with the saved components of the same file
    component_ids: dict[str, int] = dict(
        License_Component.objects.filter(
            product=vulnerability_check.product,
            branch=vulnerability_check.branch,
            origin_service=vulnerability_check.service,
            upload_filename=vulnerability_check.filename,
        ).values_list("identity_hash", "pk")
    )

    wanted_relations: set[tuple[int, int, str]] = set()
    for crypto_asset in crypto_assets:
        asset_id = asset_ids.get(crypto_asset.identity_hash)
        for relation_type, license_component in crypto_asset.unsaved_component_relations:
            component_id = component_ids.get(getattr(license_component, "identity_hash", ""))
            if asset_id and component_id:
                wanted_relations.add((asset_id, component_id, relation_type))

    existing_relations = {
        (relation.crypto_asset_id, relation.license_component_id, relation.relation_type): relation.pk
        for relation in Crypto_Asset_Component_Relation.objects.filter(crypto_asset_id__in=asset_ids.values())
    }

    obsolete_relation_ids = [pk for key, pk in existing_relations.items() if key not in wanted_relations]
    for batch in batched(obsolete_relation_ids, UPDATE_BATCH_SIZE):
        Crypto_Asset_Component_Relation.objects.filter(pk__in=batch).delete()

    Crypto_Asset_Component_Relation.objects.bulk_create(
        [
            Crypto_Asset_Component_Relation(
                crypto_asset_id=asset_id, license_component_id=component_id, relation_type=relation_type
            )
            for asset_id, component_id, relation_type in wanted_relations
            if (asset_id, component_id, relation_type) not in existing_relations
        ],
        BULK_BATCH_SIZE,
    )


def _update_existing_asset(existing_asset: Crypto_Asset, imported_asset: Crypto_Asset, now: datetime) -> bool:
    changed = False
    for field_name in UPDATE_FIELDS:
        imported_value = getattr(imported_asset, field_name)
        if getattr(existing_asset, field_name) != imported_value:
            setattr(existing_asset, field_name, imported_value)
            changed = True

    if changed:
        existing_asset.import_last_seen = now
        existing_asset.last_change = now

    return changed
