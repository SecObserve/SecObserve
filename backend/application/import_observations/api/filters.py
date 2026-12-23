from typing import Any

from django.db.models import Exists, OuterRef, Q, QuerySet
from django.db.models.lookups import IsNull
from django_filters import (
    BooleanFilter,
    CharFilter,
    ChoiceFilter,
    FilterSet,
    OrderingFilter,
)

from application.commons.api.extended_ordering_filter import ExtendedOrderingFilter
from application.import_observations.models import (
    Api_Configuration,
    Parser,
    Vulnerability_Check,
)
from application.import_observations.types import Parser_Source, Parser_Type
from application.licenses.models import License_Component


class ApiConfigurationFilter(FilterSet):
    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("product", "product"),
            ("name", "name"),
            ("parser", "parser"),
        ),
    )

    class Meta:
        model = Api_Configuration
        fields = ["product", "name", "parser"]


class VulnerabilityCheckFilter(FilterSet):
    scanner = CharFilter(field_name="scanner", lookup_expr="icontains")
    filename = CharFilter(field_name="filename", lookup_expr="icontains")
    api_configuration_name = CharFilter(field_name="api_configuration_name", lookup_expr="icontains")
    for_license_components = BooleanFilter(
        field_name="for_license_components",
        method="get_for_license_components",
    )

    def get_for_license_components(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        # field_name is used as a positional argument
        if value:
            # The last_import_licenses_* numbers can't be used, they are empty after an import with suppressed licenses
            license_components = License_Component.objects.filter(
                Q(branch=OuterRef("branch")) | Q(branch__isnull=True) & Q(IsNull(OuterRef("branch"), True)),
                Q(origin_service=OuterRef("service"))
                | Q(origin_service__isnull=True) & Q(IsNull(OuterRef("service"), True)),
                product=OuterRef("product"),
                upload_filename=OuterRef("filename"),
            )
            return queryset.filter(Exists(license_components))

        return queryset

    ordering = ExtendedOrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("product", "product"),
            (("branch__name", "service__name", "filename"), "branch_name"),
            ("service", "service_name"),
            ("scanner", "scanner_name"),
            ("filename", "filename"),
            ("api_configuration_name", "api_configuration_name"),
            ("last_import", "last_import"),
            ("last_import_observations_new", "last_import_observations_new"),
            ("last_import_observations_updated", "last_import_observations_updated"),
            ("last_import_observations_resolved", "last_import_observations_resolved"),
            ("last_import_licenses_new", "last_import_licenses_new"),
            ("last_import_licenses_updated", "last_import_licenses_updated"),
            ("last_import_licenses_deleted", "last_import_licenses_deleted"),
            ("last_import_crypto_assets_new", "last_import_crypto_assets_new"),
            ("last_import_crypto_assets_updated", "last_import_crypto_assets_updated"),
            ("last_import_crypto_assets_deleted", "last_import_crypto_assets_deleted"),
        ),
    )

    class Meta:
        model = Vulnerability_Check
        fields = ["product", "branch", "service", "scanner", "filename", "api_configuration_name"]


class ParserFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")
    type = ChoiceFilter(field_name="type", choices=Parser_Type.TYPE_CHOICES)
    source = ChoiceFilter(field_name="source", choices=Parser_Source.SOURCE_CHOICES)

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(("name", "name"), ("type", "type"), ("source", "source")),
    )

    class Meta:
        model = Parser
        fields = ["name", "type", "source"]
