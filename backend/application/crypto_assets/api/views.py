from django.db.models import Prefetch, QuerySet
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.mixins import ListModelMixin, RetrieveModelMixin
from rest_framework.serializers import BaseSerializer
from rest_framework.viewsets import GenericViewSet

from application.crypto_assets.api.filters import CryptoAssetFilter
from application.crypto_assets.api.serializers import (
    CryptoAssetListSerializer,
    CryptoAssetSerializer,
)
from application.crypto_assets.models import Crypto_Asset
from application.crypto_assets.queries.crypto_asset import get_crypto_assets


class CryptoAssetViewSet(GenericViewSet, ListModelMixin, RetrieveModelMixin):
    serializer_class = CryptoAssetSerializer
    filterset_class = CryptoAssetFilter
    queryset = Crypto_Asset.objects.none()
    filter_backends = [DjangoFilterBackend]

    def get_serializer_class(self) -> type[BaseSerializer]:
        if self.action == "list":
            return CryptoAssetListSerializer
        return super().get_serializer_class()

    def get_queryset(self) -> QuerySet[Crypto_Asset]:
        return (
            get_crypto_assets()
            .select_related("product__product_group", "branch", "origin_service")
            .prefetch_related(Prefetch("used_by", queryset=Crypto_Asset.objects.only("id", "name")))
        )
