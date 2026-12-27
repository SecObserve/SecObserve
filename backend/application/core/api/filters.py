from typing import Any, Optional

from django.db.models import OuterRef, Q, QuerySet, Subquery
from django_filters import (
    BooleanFilter,
    CharFilter,
    ChoiceFilter,
    DateTimeFromToRangeFilter,
    FilterSet,
    ModelChoiceFilter,
    MultipleChoiceFilter,
    NumberFilter,
    OrderingFilter,
)
from rest_framework.exceptions import ValidationError

from application.commons.api.extended_ordering_filter import ExtendedOrderingFilter
from application.commons.services.functions import (
    get_start_of_day,
    is_full_text_search_available,
)
from application.commons.types import Age_Choices
from application.core.models import (
    Branch,
    Component,
    Evidence,
    Observation,
    Observation_Log,
    Potential_Duplicate,
    Product,
    Product_Authorization_Group_Member,
    Product_Invitation,
    Product_Member,
    Service,
)
from application.core.queries.observation import filter_observations_full_text
from application.core.queries.product import (
    get_component_usage_filter,
    get_default_branch_filter,
    get_product_by_id,
)
from application.core.services.security_gate import get_security_gate_failing_filter
from application.core.types import Assessment_Status, Severity, Status
from application.licenses.models import License_Component


class ProductGroupFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(("name", "name"),),
    )

    class Meta:
        model = Product
        fields = ["name", "license_policy"]


class ProductFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")
    age = ChoiceFilter(field_name="age", method="get_age", choices=Age_Choices.AGE_CHOICES)
    component = NumberFilter(field_name="component", method="get_component")
    # Is evaluated in get_component, has no effect without component
    component_default_branch_only = BooleanFilter(
        field_name="component_default_branch_only", method=lambda queryset, name, value: queryset
    )

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("name", "name"),
            ("security_gate_passed", "security_gate_passed"),
            ("product_group__name", "product_group_name"),
            ("last_observation_change", "last_observation_change"),
        ),
    )

    def get_age(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        # field_name is used as a positional argument

        days = Age_Choices.get_days_from_age(value)

        if days is None:
            return queryset

        return queryset.filter(last_observation_change__gte=get_start_of_day(days))

    def get_component(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        # field_name is used as a positional argument
        default_branch_only = bool(self.form.cleaned_data.get("component_default_branch_only"))
        return queryset.filter(get_component_usage_filter(int(value), default_branch_only))

    class Meta:
        model = Product
        fields = ["name", "security_gate_passed", "product_group", "license_policy"]


class ProductMemberFilter(FilterSet):
    is_product_group = BooleanFilter(field_name="product__is_product_group")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("user__full_name", "user_data.full_name"),
            ("product__name", "product_data.name"),
            ("role", "role"),
        ),
    )

    class Meta:
        model = Product_Member
        fields = ["product", "user", "role"]


class ProductAuthorizationGroupMemberFilter(FilterSet):
    is_product_group = BooleanFilter(field_name="product__is_product_group")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("authorization_group__name", "authorization_group_data.name"),
            ("product__name", "product_data.name"),
            ("role", "role"),
        ),
    )

    class Meta:
        model = Product_Authorization_Group_Member
        fields = ["product", "authorization_group", "role"]


class ProductInvitationFilter(FilterSet):
    is_product_group = BooleanFilter(field_name="product__is_product_group")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("email", "email"),
            ("product__name", "product_data.name"),
            ("role", "role"),
            ("created", "created"),
            ("expires_at", "expires_at"),
        ),
    )

    class Meta:
        model = Product_Invitation
        fields = ["product", "email", "role", "status"]


class BranchFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")

    for_observations = BooleanFilter(
        field_name="for_observations",
        method="get_for_observations",
    )
    for_license_components = BooleanFilter(
        field_name="for_license_components",
        method="get_for_license_components",
    )

    def get_for_observations(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        # field_name is used as a positional argument
        if value:
            product_data = self.data.get("product")
            if product_data:
                product_id = int(product_data)
                observation_branches = (
                    Observation.objects.filter(product_id=product_id, branch__isnull=False)
                    .values("branch_id")
                    .distinct()
                )
                product_default_branches = (
                    Product.objects.filter(id=product_id, repository_default_branch__isnull=False)
                    .values("repository_default_branch")
                    .distinct()
                )
                return queryset.filter(Q(id__in=observation_branches) | Q(id__in=product_default_branches))

        return queryset

    def get_for_license_components(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        # field_name is used as a positional argument
        if value:
            product_data = self.data.get("product")
            if product_data:
                product_id = int(product_data)
                license_component_branches = (
                    License_Component.objects.filter(product_id=product_id, branch__isnull=False)
                    .values("branch_id")
                    .distinct()
                )
                product_default_branches = (
                    Product.objects.filter(id=product_id, repository_default_branch__isnull=False)
                    .values("repository_default_branch")
                    .distinct()
                )
                return queryset.filter(Q(id__in=license_component_branches) | Q(id__in=product_default_branches))

        return queryset

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("name", "name"),
            ("last_import", "last_import"),
            ("purl", "purl"),
            ("cpe23", "cpe23"),
        ),
    )

    class Meta:
        model = Branch
        fields = ["product", "name"]


class ServiceFilter(FilterSet):
    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(("name", "name"),),
    )

    class Meta:
        model = Service
        fields = ["product", "name"]


class ObservationFilter(FilterSet):
    title = CharFilter(field_name="title", lookup_expr="icontains")
    vulnerability_id = CharFilter(method="get_vulnerability_id")
    current_severity = MultipleChoiceFilter(field_name="current_severity", choices=Severity.SEVERITY_CHOICES)
    current_status = MultipleChoiceFilter(field_name="current_status", choices=Status.STATUS_CHOICES)
    branch_name = CharFilter(field_name="branch__name", lookup_expr="icontains")
    origin_service_name = CharFilter(field_name="origin_service__name", lookup_expr="icontains")
    origin_component_name_version = CharFilter(field_name="origin_component_name_version", lookup_expr="icontains")
    origin_docker_image_name_tag_short = CharFilter(
        field_name="origin_docker_image_name_tag_short", lookup_expr="icontains"
    )
    origin_endpoint_hostname = CharFilter(field_name="origin_endpoint_hostname", lookup_expr="icontains")
    origin_source_file = CharFilter(field_name="origin_source_file", lookup_expr="icontains")
    origin_cloud_qualified_resource = CharFilter(field_name="origin_cloud_qualified_resource", lookup_expr="icontains")
    origin_kubernetes_qualified_resource = CharFilter(
        field_name="origin_kubernetes_qualified_resource", lookup_expr="icontains"
    )
    scanner = CharFilter(field_name="scanner", lookup_expr="icontains")
    age = ChoiceFilter(field_name="age", method="get_age", choices=Age_Choices.AGE_CHOICES)
    created = DateTimeFromToRangeFilter(field_name="created")
    last_observation_log = DateTimeFromToRangeFilter(field_name="last_observation_log")
    import_last_seen = DateTimeFromToRangeFilter(field_name="import_last_seen")
    # Relative to the day of the request, so that saved reports keep "Last 30 days" instead of fixed dates
    created_age = ChoiceFilter(field_name="created", method="get_relative_age", choices=Age_Choices.AGE_CHOICES)
    import_last_seen_age = ChoiceFilter(
        field_name="import_last_seen", method="get_relative_age", choices=Age_Choices.AGE_CHOICES
    )
    assessed = BooleanFilter(field_name="last_assessment", lookup_expr="isnull", exclude=True)
    last_assessment_status = ChoiceFilter(
        method="get_last_assessment_status",
        choices=[
            choice
            for choice in Assessment_Status.ASSESSMENT_STATUS_CHOICES
            if choice[0] != Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED
        ],
    )
    product_group = ModelChoiceFilter(
        field_name="product__product_group",
        queryset=Product.objects.filter(is_product_group=True),
    )
    cve_known_exploited = BooleanFilter(field_name="cve_known_exploited", method="get_cve_known_exploited")
    default_branch = BooleanFilter(method="get_default_branch")
    full_text_search = CharFilter(method="get_full_text_search")
    fails_security_gate = BooleanFilter(method="get_fails_security_gate")

    ordering = ExtendedOrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("id", "id"),
            ("product__name", "product_data.name"),
            ("product__product_group__name", "product_data.product_group_name"),
            ("branch__name", "branch_name"),
            ("title", "title"),
            (("numerical_severity", "id"), "current_severity"),
            ("current_status", "current_status"),
            ("current_priority", "current_priority"),
            ("origin_component_name_version", "origin_component_name_version"),
            (
                "origin_docker_image_name_tag_short",
                "origin_docker_image_name_tag_short",
            ),
            ("origin_service__name", "origin_service_name"),
            ("origin_endpoint_hostname", "origin_endpoint_hostname"),
            ("origin_source_file", "origin_source_file"),
            ("origin_source_file", "origin_source_file_short"),
            ("origin_cloud_qualified_resource", "origin_cloud_qualified_resource"),
            (
                "origin_kubernetes_qualified_resource",
                "origin_kubernetes_qualified_resource",
            ),
            ("parser__name", "parser_data.name"),
            ("parser__type", "parser_data.type"),
            ("scanner", "scanner_name"),
            ("last_observation_log", "last_observation_log"),
            ("last_assessment", "last_assessment"),
            ("epss_score", "epss_score"),
            ("has_potential_duplicates", "has_potential_duplicates"),
            ("origin_component_purl_type", "origin_component_purl_type"),
            ("update_impact_score", "update_impact_score"),
            ("fix_available", "fix_available"),
        ),
    )

    class Meta:  # pylint: disable=duplicate-code
        model = Observation
        fields = [
            "product",
            "branch",
            "title",
            "current_severity",
            "current_status",
            "current_priority",
            "parser",
            "scanner",
            "upload_filename",
            "api_configuration_name",
            "origin_service",
            "has_potential_duplicates",
            "origin_component",
            "origin_component_purl_type",
            "origin_component_purl",
            "origin_component_cpe",
            "origin_component_cyclonedx_bom_link",
            "update_impact_score",
            "fix_available",
        ]

    def get_age(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        # field_name is used as a positional argument

        days = Age_Choices.get_days_from_age(value)

        if days is None:
            return queryset

        return queryset.filter(last_observation_log__gte=get_start_of_day(days))

    def get_relative_age(self, queryset: QuerySet, name: str, value: Any) -> QuerySet:
        days = Age_Choices.get_days_from_age(value)

        if days is None:
            return queryset

        return queryset.filter(**{f"{name}__gte": get_start_of_day(days)})

    def get_vulnerability_id(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: str,
    ) -> QuerySet:
        # name is used as a positional argument
        return queryset.filter(Q(vulnerability_id__icontains=value) | Q(vulnerability_id_aliases__icontains=value))

    def get_cve_known_exploited(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Optional[bool],
    ) -> QuerySet:
        # name is used as a positional argument
        if value is True:
            return queryset.exclude(cve_found_in="")
        if value is False:
            return queryset.filter(cve_found_in="")
        return queryset

    def get_default_branch(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Optional[bool],
    ) -> QuerySet:
        # name is used as a positional argument
        if value is True:
            return queryset.filter(get_default_branch_filter())
        if value is False:
            return queryset.exclude(get_default_branch_filter())
        return queryset

    def get_full_text_search(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: str,
    ) -> QuerySet:
        # name is used as a positional argument
        if not is_full_text_search_available():
            raise ValidationError("Full text search is not activated")
        return filter_observations_full_text(queryset, value)

    def get_fails_security_gate(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Optional[bool],
    ) -> QuerySet:
        # name is used as a positional argument
        product_id = self.data.get("product")
        if value is None or not product_id:
            return queryset

        product = get_product_by_id(product_id)
        if not product:
            return queryset.none()

        failing_filter = get_security_gate_failing_filter(product)
        if failing_filter is None:
            # Without a security gate, no observation fails it
            return queryset.none() if value else queryset
        if value:
            return queryset.filter(failing_filter)
        return queryset.exclude(failing_filter)

    def get_last_assessment_status(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: str,
    ) -> QuerySet:
        # name is used as a positional argument
        # Logs of imports, rules and VEX statements are auto approved, they would hide the status of the last
        # assessment. Propagated assessments are auto approved as well, but they replace the previous assessment.
        last_status = (
            Observation_Log.objects.filter(observation=OuterRef("pk"))
            .exclude(
                assessment_status=Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED,
                propagated_from__isnull=True,
            )
            .order_by("-created", "-id")
            .values("assessment_status")[:1]
        )
        return queryset.annotate(last_assessment_status_value=Subquery(last_status)).filter(
            last_assessment_status_value=value
        )


class ObservationLogFilter(FilterSet):
    age = ChoiceFilter(field_name="age", method="get_age", choices=Age_Choices.AGE_CHOICES)
    product = ModelChoiceFilter(
        field_name="observation__product",
        queryset=Product.objects.all(),
    )
    product_group = ModelChoiceFilter(
        field_name="observation__product__product_group",
        queryset=Product.objects.filter(is_product_group=True),
    )
    observation_title = CharFilter(
        field_name="observation__title",
        lookup_expr="icontains",
    )
    branch_name = CharFilter(field_name="observation__branch__name", lookup_expr="icontains")
    branch = ModelChoiceFilter(field_name="observation__branch", queryset=Branch.objects.all())
    origin_service_name = CharFilter(field_name="observation__origin_service__name", lookup_expr="icontains")
    origin_service = ModelChoiceFilter(field_name="observation__origin_service", queryset=Service.objects.all())
    origin_component_name_version = CharFilter(
        field_name="observation__origin_component_name_version", lookup_expr="icontains"
    )
    origin_docker_image_name_tag_short = CharFilter(
        field_name="observation__origin_docker_image_name_tag_short",
        lookup_expr="icontains",
    )
    origin_endpoint_hostname = CharFilter(field_name="observation__origin_endpoint_hostname", lookup_expr="icontains")
    origin_source_file = CharFilter(field_name="observation__origin_source_file", lookup_expr="icontains")
    origin_cloud_qualified_resource = CharFilter(
        field_name="observation__origin_cloud_qualified_resource",
        lookup_expr="icontains",
    )
    origin_kubernetes_qualified_resource = CharFilter(
        field_name="observation__origin_kubernetes_qualified_resource",
        lookup_expr="icontains",
    )
    origin_component_purl_type = CharFilter(field_name="observation__origin_component_purl_type")
    scanner = CharFilter(field_name="observation__scanner", lookup_expr="icontains")
    created = DateTimeFromToRangeFilter(field_name="created")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("id", "id"),
            ("user__full_name", "user_full_name"),
            ("observation__product__name", "observation_data.product_data.name"),
            (
                "observation__product__product_group__name",
                "observation_data.product_data.product_group_name",
            ),
            ("observation__branch__name", "observation_data.branch_name"),
            ("observation__title", "observation_data.title"),
            (
                "observation__origin_component_name_version",
                "observation_data.origin_component_name_version",
            ),
            ("observation__origin_service__name", "observation_data.origin_service_name"),
            (
                "observation__origin_docker_image_name_tag_short",
                "observation_data.origin_docker_image_name_tag_short",
            ),
            (
                "observation__origin_endpoint_hostname",
                "observation_data.origin_endpoint_hostname",
            ),
            ("observation__origin_source_file", "observation_data.origin_source_file"),
            (
                "observation__origin_cloud_qualified_resource",
                "observation_data.origin_cloud_qualified_resource",
            ),
            (
                "observation__origin_kubernetes_qualified_resource",
                "observation_data.origin_kubernetes_qualified_resource",
            ),
            ("severity", "severity"),
            ("status", "status"),
            ("priority", "priority"),
            ("comment", "comment"),
            ("created", "created"),
            ("assessment_status", "assessment_status"),
            ("approval_date", "approval_date"),
            ("approval_user__full_name", "approval_user_full_name"),
            ("vex_justification", "vex_justification"),
        ),
    )

    class Meta:
        model = Observation_Log
        fields = ["observation", "user", "assessment_status", "status", "severity"]

    def get_age(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        # field_name is used as a positional argument

        days = Age_Choices.get_days_from_age(value)

        if days is None:
            return queryset

        return queryset.filter(created__gte=get_start_of_day(days))


class EvidenceFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(("name", "name"), ("observation", "observation")),
    )

    class Meta:
        model = Evidence
        fields = ["name", "observation"]


class PotentialDuplicateFilter(FilterSet):
    status = MultipleChoiceFilter(
        field_name="potential_duplicate_observation__current_status",
        choices=Status.STATUS_CHOICES,
    )

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            (
                "potential_duplicate_observation__title",
                "potential_duplicate_observation.title",
            ),
            (
                "potential_duplicate_observation__numerical_severity",
                "potential_duplicate_observation.current_severity",
            ),
            (
                "potential_duplicate_observation__current_status",
                "potential_duplicate_observation.current_status",
            ),
            (
                "potential_duplicate_observation__origin_service__name",
                "potential_duplicate_observation.origin_service_name",
            ),
            (
                "potential_duplicate_observation__origin_component_name_version",
                "potential_duplicate_observation.origin_component_name_version",
            ),
            (
                "potential_duplicate_observation__origin_docker_image_name_tag_short",
                "potential_duplicate_observation.origin_docker_image_name_tag_short",
            ),
            (
                "potential_duplicate_observation__origin_endpoint_hostname",
                "potential_duplicate_observation.origin_endpoint_hostname",
            ),
            (
                "potential_duplicate_observation__origin_source_file",
                "potential_duplicate_observation.origin_source_file",
            ),
            (
                "potential_duplicate_observation__origin_cloud_qualified_resource",
                "potential_duplicate_observation.origin_cloud_qualified_resource",
            ),
            (
                "potential_duplicate_observation__origin_kubernetes_qualified_resource",
                "potential_duplicate_observation__origin_kubernetes_qualified_resource",
            ),
            (
                "potential_duplicate_observation__scanner",
                "potential_duplicate_observation.scanner_name",
            ),
            (
                "potential_duplicate_observation__last_observation_log",
                "potential_duplicate_observation.last_observation_log",
            ),
        ),
    )

    class Meta:
        model = Potential_Duplicate
        fields = ["observation"]


class ComponentFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")
    version = CharFilter(field_name="version", lookup_expr="icontains")
    name_version = CharFilter(field_name="name_version", lookup_expr="icontains")
    purl_namespace = CharFilter(field_name="purl_namespace", lookup_expr="icontains")
    # has_active_observations, has_inactive_observations and has_licenses are annotated in get_components()
    has_active_observations = BooleanFilter(field_name="has_active_observations")
    has_inactive_observations = BooleanFilter(field_name="has_inactive_observations")
    has_licenses = BooleanFilter(field_name="has_licenses")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("name_version", "name_version"),
            ("purl_type", "purl_type"),
            ("purl_namespace", "purl_namespace"),
            ("type", "type"),
        ),
    )

    class Meta:  # pylint: disable=duplicate-code
        model = Component
        fields = [
            "name_version",
            "purl_type",
            "purl_namespace",
            "type",
        ]
