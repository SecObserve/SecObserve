from typing import Any

from django.db.models import Exists, IntegerField, OuterRef, QuerySet
from django.db.models.functions import Coalesce
from django_filters import (
    BooleanFilter,
    CharFilter,
    ChoiceFilter,
    DateTimeFilter,
    FilterSet,
    NumberFilter,
    OrderingFilter,
)

from application.commons.api.extended_ordering_filter import ExtendedOrderingFilter
from application.import_observations.models import (
    Api_Configuration,
    Parser,
    Uploaded_File,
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
            # Null is replaced by 0, because databases join by equality much faster than with an additional null check
            license_components = License_Component.objects.alias(
                branch_or_0=Coalesce("branch_id", 0, output_field=IntegerField()),
                service_or_0=Coalesce("origin_service_id", 0, output_field=IntegerField()),
            ).filter(
                branch_or_0=Coalesce(OuterRef("branch_id"), 0, output_field=IntegerField()),
                service_or_0=Coalesce(OuterRef("service_id"), 0, output_field=IntegerField()),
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


class UploadedFileFilter(FilterSet):
    # Not a model choice, the product may have been deleted
    product = NumberFilter(field_name="product_id")
    branch_name = CharFilter(field_name="branch_name", lookup_expr="icontains")
    service_name = CharFilter(field_name="service_name", lookup_expr="icontains")
    filename = CharFilter(field_name="filename", lookup_expr="icontains")
    scanner = CharFilter(field_name="scanner", lookup_expr="icontains")
    created_after = DateTimeFilter(field_name="created", lookup_expr="gte")
    created_before = DateTimeFilter(field_name="created", lookup_expr="lt")

    ordering = OrderingFilter(
        fields=(
            ("created", "created"),
            ("branch_name", "branch_name"),
            ("service_name", "service_name"),
            ("filename", "filename"),
            ("scanner", "scanner"),
            ("size", "size"),
            ("user_full_name", "user_full_name"),
            ("storage_state", "storage_state"),
        ),
    )

    class Meta:
        model = Uploaded_File
        fields = ["storage_state", "sha256"]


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
