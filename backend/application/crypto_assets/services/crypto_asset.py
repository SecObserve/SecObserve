import hashlib
from json import dumps, loads
from typing import Any

from rest_framework.exceptions import ValidationError

from application.core.models import Product
from application.crypto_assets.models import Crypto_Asset

# Keys of the cryptoProperties that hold bom-refs of other assets, see CycloneDXParser._get_crypto_refs
REFERENCE_KEYS = {
    "algorithm",
    "algorithmRef",
    "algorithms",
    "cryptoRefArray",
    "relatedCryptographicAssets",
    "signatureAlgorithmRef",
    "subjectPublicKeyRef",
}
# Keys of the cryptoProperties that change during the lifecycle of an asset, without changing its identity
LIFECYCLE_KEYS = {
    "activationDate",
    "certificateState",
    "deactivationDate",
    "destructionDate",
    "revocationDate",
    "state",
    "updateDate",
}
IGNORED_KEYS = REFERENCE_KEYS | LIFECYCLE_KEYS
# Keys of the ikev2TransformTypes, they hold lists of bom-refs in CycloneDX 1.6 and objects in 1.7
IKEV2_TRANSFORM_KEYS = {"encr", "prf", "integ", "ke", "auth"}


def get_identity_hash(crypto_asset: Crypto_Asset) -> str:
    # Crypto assets have no version, the content of the cryptoProperties tells assets with the same name apart.
    # Bom-refs are not used, not even in references to other assets, because some producers generate
    # random UUIDs for each scan. The references are stored as relations instead.
    # Lifecycle states and dates are not used either, so that e.g. a revoked key stays the same asset.
    crypto_properties = _identity_properties(loads(crypto_asset.crypto_properties or "{}"))
    hash_string = crypto_asset.name + dumps(crypto_properties, sort_keys=True)
    return hashlib.sha256(hash_string.encode("utf-8")).hexdigest()


def _identity_properties(value: Any, key: str = "") -> Any:
    if isinstance(value, dict):
        return {
            item_key: _identity_properties(item, item_key)
            for item_key, item in value.items()
            if item_key not in IGNORED_KEYS
        }
    if isinstance(value, list):
        if key in IKEV2_TRANSFORM_KEYS:
            value = [item for item in value if not isinstance(item, str)]
        return [_identity_properties(item) for item in value]
    return value


def crypto_assets_bulk_delete(product: Product, crypto_asset_ids: list[int]) -> None:
    crypto_assets = Crypto_Asset.objects.filter(id__in=crypto_asset_ids, product=product)
    if crypto_assets.count() != len(set(crypto_asset_ids)):
        raise ValidationError("Some crypto assets do not exist or do not belong to the product")

    # Their relations to other crypto assets are deleted by cascade
    crypto_assets.delete()
