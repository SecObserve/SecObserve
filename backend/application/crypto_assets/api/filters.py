from typing import Any

from django.db.models import QuerySet
from django_filters import (
    CharFilter,
    ChoiceFilter,
    FilterSet,
    ModelChoiceFilter,
    NumberFilter,
    OrderingFilter,
)

from application.core.models import Product
from application.crypto_assets.models import Crypto_Asset
from application.crypto_assets.types import Crypto_Component_Relation_Type

# Filters on the component relations and their lookups. They have to match the same relation,
# e.g. the component that uses an asset, so they are applied together in one filter() call.
COMPONENT_RELATION_LOOKUPS = {
    "license_component": "component_relations__license_component",
    "component": "component_relations__license_component__component_name_version__icontains",
    "component_relation": "component_relations__relation_type",
}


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
    # Assets that are provided or used by the given license component or a component with this name
    license_component = NumberFilter(method="filter_component_relations")
    component = CharFilter(method="filter_component_relations")
    component_relation = ChoiceFilter(
        choices=Crypto_Component_Relation_Type.TYPE_CHOICES, method="filter_component_relations"
    )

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

    def filter_component_relations(  # pylint: disable=unused-argument
        self, queryset: QuerySet, name: str, value: Any
    ) -> QuerySet:
        filter_names = [
            filter_name
            for filter_name in COMPONENT_RELATION_LOOKUPS
            if self.form.cleaned_data.get(filter_name) not in (None, "")
        ]
        # Called for each of these filters that has a value: the first one applies all lookups
        if name != filter_names[0]:
            return queryset
        return queryset.filter(
            **{
                COMPONENT_RELATION_LOOKUPS[filter_name]: self.form.cleaned_data[filter_name]
                for filter_name in filter_names
            }
        ).distinct()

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
