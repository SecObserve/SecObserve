from django_filters import CharFilter, FilterSet, NumberFilter, OrderingFilter

from application.crypto_assets.models import Crypto_Asset


class CryptoAssetFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")
    algorithm = CharFilter(field_name="algorithm", lookup_expr="icontains")
    # Assets that use the given asset
    uses = NumberFilter(field_name="related_assets")
    # Assets that are used by the given asset
    used_by = NumberFilter(field_name="used_by")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("name", "name"),
            ("asset_type", "asset_type"),
            ("algorithm", "algorithm"),
            ("key_size", "key_size"),
            ("not_valid_after", "not_valid_after"),
            ("branch__name", "branch_name"),
            ("origin_service__name", "origin_service_name"),
            ("last_change", "last_change"),
        ),
    )

    class Meta:
        model = Crypto_Asset
        fields = ["product", "branch", "origin_service", "asset_type"]
