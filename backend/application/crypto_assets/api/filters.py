from django_filters import (
    CharFilter,
    FilterSet,
    ModelChoiceFilter,
    NumberFilter,
    OrderingFilter,
)

from application.core.models import Product
from application.crypto_assets.models import Crypto_Asset


class CryptoAssetFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")
    algorithm = CharFilter(field_name="algorithm", lookup_expr="icontains")
    algorithm_family = CharFilter(field_name="algorithm_family", lookup_expr="icontains")
    product_group = ModelChoiceFilter(
        field_name="product__product_group",
        queryset=Product.objects.filter(is_product_group=True),
    )
    branch_name = CharFilter(field_name="branch__name", lookup_expr="icontains")
    # Assets that use the given asset
    uses = NumberFilter(field_name="related_assets")
    # Assets that are used by the given asset
    used_by = NumberFilter(field_name="used_by")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("product__name", "product_name"),
            ("product__product_group__name", "product_group_name"),
            ("name", "name"),
            ("asset_type", "asset_type"),
            ("material_type", "material_type"),
            ("algorithm", "algorithm"),
            ("primitive", "primitive"),
            ("algorithm_family", "algorithm_family"),
            ("key_size", "key_size"),
            ("nist_quantum_security_level", "nist_quantum_security_level"),
            ("not_valid_after", "not_valid_after"),
            ("branch__name", "branch_name"),
            ("origin_service__name", "origin_service_name"),
            ("last_change", "last_change"),
        ),
    )

    class Meta:
        model = Crypto_Asset
        fields = [
            "product",
            "branch",
            "origin_service",
            "asset_type",
            "material_type",
            "primitive",
            "nist_quantum_security_level",
        ]
