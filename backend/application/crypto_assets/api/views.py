from django.db.models import Prefetch, QuerySet
from django.http import FileResponse
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import action
from rest_framework.mixins import ListModelMixin, RetrieveModelMixin
from rest_framework.request import Request
from rest_framework.serializers import BaseSerializer
from rest_framework.viewsets import GenericViewSet

from application.commons.services.export import excel_response
from application.crypto_assets.api.filters import CryptoAssetFilter
from application.crypto_assets.api.serializers import (
    CryptoAssetListSerializer,
    CryptoAssetSerializer,
)
from application.crypto_assets.models import (
    Crypto_Asset,
    Crypto_Asset_Component_Relation,
)
from application.crypto_assets.queries.crypto_asset import get_crypto_assets
from application.crypto_assets.services.export_crypto_assets import (
    export_crypto_assets_csv,
    export_crypto_assets_excel,
)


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
        crypto_assets = (
            get_crypto_assets()
            .select_related("product__product_group", "branch", "origin_service")
            .prefetch_related(Prefetch("used_by", queryset=Crypto_Asset.objects.only("id", "name")))
        )
        if self.action == "retrieve":
            crypto_assets = crypto_assets.prefetch_related(
                Prefetch(
                    "component_relations",
                    queryset=Crypto_Asset_Component_Relation.objects.select_related("license_component").order_by(
                        "license_component__component_name_version", "relation_type"
                    ),
                )
            )
        return crypto_assets

    @extend_schema(methods=["GET"], responses={200: None})
    @action(detail=False, methods=["get"])
    def export_excel(self, request: Request) -> FileResponse:
        crypto_assets = self.filter_queryset(get_crypto_assets())
        return excel_response(export_crypto_assets_excel(crypto_assets), "crypto_assets.xlsx")

    @extend_schema(methods=["GET"], responses={200: None})
    @action(detail=False, methods=["get"])
    def export_csv(self, request: Request) -> FileResponse:
        crypto_assets = self.filter_queryset(get_crypto_assets())
        return export_crypto_assets_csv(crypto_assets)
