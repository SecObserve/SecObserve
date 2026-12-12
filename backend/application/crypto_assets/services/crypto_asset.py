import hashlib
from json import dumps, loads
from typing import Any

from rest_framework.exceptions import ValidationError

from application.core.models import Product
from application.crypto_assets.models import Crypto_Asset

# Keys of the cryptoProperties that hold bom-refs of other assets, see CycloneDXParser._get_crypto_refs
REFERENCE_KEYS = {
    "algorithmRef",
    "algorithms",
    "cryptoRefArray",
    "relatedCryptographicAssets",
    "signatureAlgorithmRef",
    "subjectPublicKeyRef",
}


def get_identity_hash(crypto_asset: Crypto_Asset) -> str:
    # Crypto assets have no version, the content of the cryptoProperties tells assets with the same name apart.
    # Bom-refs are not used, not even in references to other assets, because some producers generate
    # random UUIDs for each scan. The references are stored as relations instead.
    crypto_properties = _without_references(loads(crypto_asset.crypto_properties or "{}"))
    hash_string = crypto_asset.name + dumps(crypto_properties, sort_keys=True)
    return hashlib.sha256(hash_string.encode("utf-8")).hexdigest()


def _without_references(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _without_references(item) for key, item in value.items() if key not in REFERENCE_KEYS}
    if isinstance(value, list):
        return [_without_references(item) for item in value]
    return value


def crypto_assets_bulk_delete(product: Product, crypto_asset_ids: list[int]) -> None:
    crypto_assets = Crypto_Asset.objects.filter(id__in=crypto_asset_ids, product=product)
    if crypto_assets.count() != len(set(crypto_asset_ids)):
        raise ValidationError("Some crypto assets do not exist or do not belong to the product")

    # Their relations to other crypto assets are deleted by cascade
    crypto_assets.delete()
