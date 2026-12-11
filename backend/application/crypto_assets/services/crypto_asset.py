import hashlib

from rest_framework.exceptions import ValidationError

from application.core.models import Product
from application.crypto_assets.models import Crypto_Asset


def get_identity_hash(crypto_asset: Crypto_Asset) -> str:
    # Crypto assets have no version, the content of the cryptoProperties tells assets with the same name apart.
    # The bom-ref is not used, because some producers generate random UUIDs for each scan.
    hash_string = crypto_asset.name + crypto_asset.crypto_properties
    return hashlib.sha256(hash_string.encode("utf-8")).hexdigest()


def crypto_assets_bulk_delete(product: Product, crypto_asset_ids: list[int]) -> None:
    crypto_assets = Crypto_Asset.objects.filter(id__in=crypto_asset_ids, product=product)
    if crypto_assets.count() != len(set(crypto_asset_ids)):
        raise ValidationError("Some crypto assets do not exist or do not belong to the product")

    # Their relations to other crypto assets are deleted by cascade
    crypto_assets.delete()
