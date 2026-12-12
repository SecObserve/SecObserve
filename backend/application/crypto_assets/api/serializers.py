from rest_framework.serializers import (
    CharField,
    IntegerField,
    ListField,
    ModelSerializer,
    Serializer,
    SerializerMethodField,
)

from application.crypto_assets.models import Crypto_Asset


class CryptoAssetListSerializer(ModelSerializer):
    branch_name = CharField(source="branch.name", default="", read_only=True)
    origin_service_name = CharField(source="origin_service.name", default="", read_only=True)
    used_by_names = SerializerMethodField()
    product_name = CharField(source="product.name", read_only=True)
    product_group_name = CharField(source="product.product_group.name", default="", read_only=True)

    class Meta:
        model = Crypto_Asset
        exclude = ["crypto_properties", "locations", "related_assets"]

    def get_used_by_names(self, obj: Crypto_Asset) -> str:
        # e.g. the certificate that uses a key
        return ", ".join(sorted(used_by.name for used_by in obj.used_by.all()))


class CryptoAssetSerializer(CryptoAssetListSerializer):
    class Meta:
        model = Crypto_Asset
        exclude = ["related_assets"]


class CryptoAssetBulkDeleteSerializer(Serializer):
    crypto_assets = ListField(child=IntegerField(min_value=1), min_length=0, max_length=250, required=True)
