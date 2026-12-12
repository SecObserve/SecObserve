from decimal import Decimal
from typing import Any

from dirtyfields import DirtyFieldsMixin
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import (
    CASCADE,
    PROTECT,
    RESTRICT,
    SET_NULL,
    BooleanField,
    CharField,
    DateField,
    DateTimeField,
    DecimalField,
    ForeignKey,
    Index,
    IntegerField,
    JSONField,
    ManyToManyField,
    Model,
    Q,
    TextField,
    UniqueConstraint,
)
from django.utils import timezone
from encrypted_model_fields.fields import EncryptedCharField

from application.access_control.models import Authorization_Group, User
from application.core.types import (
    Assessment_Status,
    OSVLinuxDistribution,
    Product_Invitation_Status,
    Severity,
    Status,
    VEX_Justification,
)
from application.issue_tracker.types import Issue_Tracker
from application.licenses.types import Component_Type


class Product(Model, DirtyFieldsMixin):  # pylint: disable=too-many-instance-attributes
    name = CharField(max_length=255, unique=True)
    description = TextField(max_length=2048, blank=True)

    is_product_group = BooleanField(default=False)
    product_group = ForeignKey("self", on_delete=CASCADE, related_name="products", null=True, blank=True)
    purl = CharField(max_length=255, blank=True)
    cpe23 = CharField(max_length=255, blank=True)

    repository_prefix = CharField(max_length=255, blank=True)
    repository_default_branch = ForeignKey(
        "Branch",
        on_delete=SET_NULL,
        related_name="repository_default_branch",
        null=True,
    )
    repository_branch_housekeeping_active = BooleanField(null=True)
    repository_branch_housekeeping_keep_inactive_days = IntegerField(
        null=True, validators=[MinValueValidator(1), MaxValueValidator(999999)]
    )
    repository_branch_housekeeping_exempt_branches = CharField(max_length=255, blank=True)

    security_gate_passed = BooleanField(null=True)
    security_gate_active = BooleanField(null=True)
    security_gate_threshold_critical = IntegerField(
        null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)]
    )
    security_gate_threshold_high = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])
    security_gate_threshold_medium = IntegerField(
        null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)]
    )
    security_gate_threshold_low = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])
    security_gate_threshold_none = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])
    security_gate_threshold_unknown = IntegerField(
        null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)]
    )
    security_gate_priority_thresholds = JSONField(null=True, blank=True)

    members: ManyToManyField = ManyToManyField(
        User, through="Product_Member", related_name="product_members", blank=True
    )
    authorization_group_members: ManyToManyField = ManyToManyField(
        Authorization_Group,
        through="Product_Authorization_Group_Member",
        related_name="authorization_groups",
        blank=True,
    )

    assessment_approvers: ManyToManyField = ManyToManyField(
        User,
        related_name="assessment_approver_for_products",
        blank=True,
    )
    assessment_approver_authorization_groups: ManyToManyField = ManyToManyField(
        Authorization_Group,
        related_name="assessment_approver_group_for_products",
        blank=True,
    )

    apply_general_rules = BooleanField(default=True)

    notification_ms_teams_webhook = TextField(max_length=2048, blank=True)
    notification_slack_webhook = TextField(max_length=2048, blank=True)
    notification_email_to = CharField(max_length=255, blank=True)

    observation_notification_min_severity = CharField(max_length=12, choices=Severity.SEVERITY_CHOICES, blank=True)
    observation_notification_statuses = CharField(max_length=255, blank=True)
    observation_notification_min_priority = IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(99)], null=True
    )

    issue_tracker_active = BooleanField(default=False)
    issue_tracker_type = CharField(max_length=12, choices=Issue_Tracker.ISSUE_TRACKER_TYPE_CHOICES, blank=True)
    issue_tracker_base_url = CharField(max_length=255, blank=True)
    issue_tracker_username = CharField(max_length=255, blank=True)
    issue_tracker_api_key = EncryptedCharField(max_length=255, blank=True)  # nosemgrep
    # We treat EncryptedCharField as a regular CharField
    issue_tracker_project_id = CharField(max_length=255, blank=True)
    issue_tracker_labels = CharField(max_length=255, blank=True)
    issue_tracker_issue_type = CharField(max_length=255, blank=True)
    issue_tracker_status_closed = CharField(max_length=255, blank=True)
    issue_tracker_minimum_severity = CharField(max_length=12, choices=Severity.SEVERITY_CHOICES, blank=True)

    last_observation_change = DateTimeField(default=timezone.now)
    last_license_change = DateTimeField(default=timezone.now)

    assessments_need_approval = BooleanField(default=False)
    new_observations_in_review = BooleanField(default=False)
    product_rules_need_approval = BooleanField(default=False)

    risk_acceptance_expiry_active = BooleanField(null=True)
    risk_acceptance_expiry_days = IntegerField(
        null=True,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Days before risk acceptance expires, 0 means no expiry",
    )

    license_policy = ForeignKey(
        "licenses.License_Policy",
        on_delete=PROTECT,
        related_name="product",
        null=True,
        blank=True,
    )

    osv_enabled = BooleanField(default=True)
    osv_linux_distribution = CharField(
        max_length=12,
        choices=OSVLinuxDistribution.OSV_LINUX_DISTRIBUTION_CHOICES,
        blank=True,
    )
    osv_linux_release = CharField(max_length=255, blank=True)
    automatic_osv_scanning_enabled = BooleanField(default=False)

    vulnerablecode_enabled = BooleanField(default=True)
    automatic_vulnerablecode_scanning_enabled = BooleanField(default=False)

    propagate_branches = JSONField(blank=True, null=True)
    propagate_branches_new_assessment = BooleanField(default=True)
    propagate_branches_new_observation = BooleanField(default=True)

    has_cloud_resource = BooleanField(default=False)
    has_component = BooleanField(default=False)
    has_docker_image = BooleanField(default=False)
    has_endpoint = BooleanField(default=False)
    has_kubernetes_resource = BooleanField(default=False)
    has_source = BooleanField(default=False)
    has_potential_duplicates = BooleanField(default=False)

    class Meta:
        indexes = [
            Index(fields=["name"]),
        ]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.active_critical_observation_count: int | None = None
        self.active_high_observation_count: int | None = None
        self.active_medium_observation_count: int | None = None
        self.active_low_observation_count: int | None = None
        self.active_none_observation_count: int | None = None
        self.active_unknown_observation_count: int | None = None

        self.forbidden_licenses_count: int | None = None
        self.review_required_licenses_count: int | None = None
        self.unknown_licenses_count: int | None = None
        self.allowed_licenses_count: int | None = None
        self.ignored_licenses_count: int | None = None

        # Set while an import in a transaction runs, which writes last_observation_change once at its end
        self.defer_observation_change = False

        super().__init__(*args, **kwargs)

    def __str__(self) -> str:
        return self.name

    def save(self, *args: Any, **kwargs: Any) -> None:
        # An instance loaded before a concurrent change must not reset the change timestamps,
        # the product metrics are only recalculated when they change.
        if not self._state.adding and kwargs.get("update_fields") is None:
            unchanged_fields = {"last_observation_change", "last_license_change"} - self.get_dirty_fields().keys()
            if unchanged_fields:
                deferred_fields = self.get_deferred_fields()
                kwargs["update_fields"] = [
                    field.name
                    for field in self._meta.concrete_fields
                    if not field.primary_key
                    and field.name not in unchanged_fields
                    and field.attname not in deferred_fields
                ]
        super().save(*args, **kwargs)


class Branch(Model, DirtyFieldsMixin):
    product = ForeignKey(Product, on_delete=CASCADE)
    name = CharField(max_length=255)
    is_default_branch = BooleanField(default=False)
    last_import = DateTimeField(null=True)
    housekeeping_protect = BooleanField(default=False)
    purl = CharField(max_length=255, blank=True)
    cpe23 = CharField(max_length=255, blank=True)
    osv_linux_distribution = CharField(
        max_length=12,
        choices=OSVLinuxDistribution.OSV_LINUX_DISTRIBUTION_CHOICES,
        blank=True,
    )
    osv_linux_release = CharField(max_length=255, blank=True)

    class Meta:
        unique_together = (
            "product",
            "name",
        )
        indexes = [
            Index(fields=["name"]),
        ]

    def __str__(self) -> str:
        return self.name


class Service(Model, DirtyFieldsMixin):
    product = ForeignKey(Product, on_delete=CASCADE)
    name = CharField(max_length=255)

    class Meta:
        unique_together = (
            "product",
            "name",
        )
        indexes = [
            Index(fields=["name"]),
        ]

    def __str__(self) -> str:
        return self.name


class Product_Member(Model, DirtyFieldsMixin):
    product = ForeignKey(Product, on_delete=CASCADE)
    user = ForeignKey(User, on_delete=CASCADE)
    role = IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])

    class Meta:
        unique_together = (
            "product",
            "user",
        )

    def __str__(self) -> str:
        return f"{self.product} / {self.user}"


class Product_Invitation(Model, DirtyFieldsMixin):
    product = ForeignKey(Product, on_delete=CASCADE, related_name="invitations")
    email = CharField(max_length=254)
    role = IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    invited_by = ForeignKey(
        User,
        on_delete=SET_NULL,
        related_name="product_invitations_invited_by",
        null=True,
    )
    created = DateTimeField(auto_now_add=True)
    expires_at = DateTimeField()
    status = CharField(
        max_length=16,
        choices=Product_Invitation_Status.INVITATION_STATUS_CHOICES,
        default=Product_Invitation_Status.INVITATION_STATUS_PENDING,
    )

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["product", "email"],
                condition=Q(status=Product_Invitation_Status.INVITATION_STATUS_PENDING),
                name="unique_pending_invitation_per_product_email",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product} / {self.email}"


class Product_Authorization_Group_Member(Model, DirtyFieldsMixin):
    product = ForeignKey(Product, on_delete=CASCADE)
    authorization_group = ForeignKey(Authorization_Group, on_delete=CASCADE)
    role = IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])

    class Meta:
        unique_together = (
            "product",
            "authorization_group",
        )

    def __str__(self) -> str:
        return f"{self.product} / {self.authorization_group}"


class Component(Model):
    identity_hash = CharField(max_length=64, unique=True)
    name = CharField(max_length=255)
    version = CharField(max_length=255, blank=True)
    name_version = CharField(max_length=513, blank=True)
    type = CharField(max_length=24, blank=True)
    purl = CharField(max_length=255, blank=True)
    purl_type = CharField(max_length=16, blank=True)
    purl_namespace = CharField(max_length=255, blank=True)

    class Meta:
        indexes = [
            Index(fields=["name_version"]),
            Index(fields=["purl"]),
        ]

    def __str__(self) -> str:
        return f"{self.name_version} ({self.purl_type})" if self.purl_type else self.name_version


class Observation(Model):
    product = ForeignKey(Product, on_delete=CASCADE)
    branch = ForeignKey(Branch, on_delete=CASCADE, null=True)
    parser = ForeignKey("import_observations.Parser", on_delete=PROTECT)
    title = CharField(max_length=255)
    description = TextField(max_length=4096, blank=True)
    recommendation = TextField(max_length=2048, blank=True)

    current_severity = CharField(max_length=12, choices=Severity.SEVERITY_CHOICES)
    numerical_severity = IntegerField(validators=[MinValueValidator(1), MaxValueValidator(6)])
    parser_severity = CharField(max_length=12, choices=Severity.SEVERITY_CHOICES, blank=True)
    rule_severity = CharField(max_length=12, choices=Severity.SEVERITY_CHOICES, blank=True)
    rule_rego_severity = CharField(max_length=12, choices=Severity.SEVERITY_CHOICES, blank=True)
    assessment_severity = CharField(max_length=12, choices=Severity.SEVERITY_CHOICES, blank=True)

    current_status = CharField(max_length=16, choices=Status.STATUS_CHOICES)
    parser_status = CharField(max_length=16, choices=Status.STATUS_CHOICES, blank=True)
    vex_status = CharField(max_length=16, choices=Status.STATUS_CHOICES, blank=True)
    rule_status = CharField(max_length=16, choices=Status.STATUS_CHOICES, blank=True)
    rule_rego_status = CharField(max_length=16, choices=Status.STATUS_CHOICES, blank=True)
    assessment_status = CharField(max_length=16, choices=Status.STATUS_CHOICES, blank=True)

    current_priority = IntegerField(validators=[MinValueValidator(1), MaxValueValidator(99)], null=True)
    rule_priority = IntegerField(validators=[MinValueValidator(1), MaxValueValidator(99)], null=True)
    rule_rego_priority = IntegerField(validators=[MinValueValidator(1), MaxValueValidator(99)], null=True)
    assessment_priority = IntegerField(validators=[MinValueValidator(1), MaxValueValidator(99)], null=True)

    scanner_observation_id = CharField(max_length=255, blank=True)
    vulnerability_id = CharField(max_length=255, blank=True)
    vulnerability_id_aliases = CharField(max_length=512, blank=True)

    origin_component = ForeignKey(Component, on_delete=SET_NULL, null=True)
    origin_component_name = CharField(max_length=255, blank=True)
    origin_component_version = CharField(max_length=255, blank=True)
    origin_component_name_version = CharField(max_length=513, blank=True)
    origin_component_type = CharField(max_length=24, choices=Component_Type.TYPE_CHOICES, blank=True)
    origin_component_purl = CharField(max_length=255, blank=True)
    origin_component_purl_type = CharField(max_length=16, blank=True)
    origin_component_cpe = CharField(max_length=255, blank=True)
    origin_component_dependencies = TextField(max_length=32768, blank=True)
    origin_component_cyclonedx_bom_link = CharField(max_length=512, blank=True)
    origin_component_url = CharField(max_length=2048, blank=True)

    origin_docker_image_name = CharField(max_length=255, blank=True)
    origin_docker_image_tag = CharField(max_length=255, blank=True)
    origin_docker_image_name_tag = CharField(max_length=513, blank=True)
    origin_docker_image_name_tag_short = CharField(max_length=513, blank=True)
    origin_docker_image_digest = CharField(max_length=255, blank=True)

    origin_endpoint_url = TextField(max_length=2048, blank=True)
    origin_endpoint_scheme = CharField(max_length=255, blank=True)
    origin_endpoint_hostname = CharField(max_length=255, blank=True)
    origin_endpoint_port = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(65535)])
    origin_endpoint_path = TextField(max_length=2048, blank=True)
    origin_endpoint_params = TextField(max_length=2048, blank=True)
    origin_endpoint_query = TextField(max_length=2048, blank=True)
    origin_endpoint_fragment = TextField(max_length=2048, blank=True)

    origin_service = ForeignKey(Service, on_delete=RESTRICT, null=True)

    origin_source_file = CharField(max_length=255, blank=True)
    origin_source_line_start = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])
    origin_source_line_end = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])

    origin_source_file_link = CharField(max_length=2048, blank=True)

    origin_cloud_provider = CharField(max_length=255, blank=True)
    origin_cloud_account_subscription_project = CharField(max_length=255, blank=True)
    origin_cloud_resource = CharField(max_length=255, blank=True)
    origin_cloud_resource_type = CharField(max_length=255, blank=True)
    origin_cloud_qualified_resource = CharField(max_length=255, blank=True)

    origin_kubernetes_cluster = CharField(max_length=255, blank=True)
    origin_kubernetes_namespace = CharField(max_length=255, blank=True)
    origin_kubernetes_resource_type = CharField(max_length=255, blank=True)
    origin_kubernetes_resource_name = CharField(max_length=255, blank=True)
    origin_kubernetes_qualified_resource = CharField(max_length=255, blank=True)

    cvss3_score = DecimalField(max_digits=3, decimal_places=1, null=True)
    cvss3_vector = CharField(max_length=255, blank=True)
    cvss4_score = DecimalField(max_digits=3, decimal_places=1, null=True)
    cvss4_vector = CharField(max_length=255, blank=True)
    cve_found_in = CharField(max_length=255, blank=True)

    cwe = IntegerField(null=True, validators=[MinValueValidator(1), MaxValueValidator(999999)])

    epss_score = DecimalField(
        max_digits=6,
        decimal_places=3,
        null=True,
        validators=[MinValueValidator(Decimal(0)), MaxValueValidator(Decimal(100))],
    )
    epss_percentile = DecimalField(
        max_digits=6,
        decimal_places=3,
        null=True,
        validators=[MinValueValidator(Decimal(0)), MaxValueValidator(Decimal(100))],
    )

    found = DateField(null=True)
    scanner = CharField(max_length=255, blank=True)
    upload_filename = CharField(max_length=255, blank=True)
    api_configuration_name = CharField(max_length=255, blank=True)
    import_last_seen = DateTimeField()
    created = DateTimeField(auto_now_add=True)
    modified = DateTimeField(auto_now=True)
    last_observation_log = DateTimeField(default=timezone.now)
    last_assessment = DateTimeField(null=True)
    identity_hash = CharField(max_length=64)

    general_rule = ForeignKey(
        "rules.Rule",
        related_name="general_rules",
        blank=True,
        null=True,
        on_delete=RESTRICT,
    )
    product_rule = ForeignKey(
        "rules.Rule",
        related_name="product_rules",
        blank=True,
        null=True,
        on_delete=RESTRICT,
    )

    general_rule_rego = ForeignKey(
        "rules.Rule",
        related_name="general_rules_rego",
        blank=True,
        null=True,
        on_delete=RESTRICT,
    )
    product_rule_rego = ForeignKey(
        "rules.Rule",
        related_name="product_rules_rego",
        blank=True,
        null=True,
        on_delete=RESTRICT,
    )

    issue_tracker_issue_id = CharField(max_length=255, blank=True)
    issue_tracker_issue_closed = BooleanField(default=False)
    issue_tracker_jira_initial_status = CharField(max_length=255, blank=True)

    has_potential_duplicates = BooleanField(default=False)

    current_vex_justification = CharField(
        max_length=64, choices=VEX_Justification.VEX_JUSTIFICATION_CHOICES, blank=True
    )
    parser_vex_justification = CharField(max_length=64, choices=VEX_Justification.VEX_JUSTIFICATION_CHOICES, blank=True)
    vex_vex_justification = CharField(max_length=64, choices=VEX_Justification.VEX_JUSTIFICATION_CHOICES, blank=True)
    rule_vex_justification = CharField(max_length=64, choices=VEX_Justification.VEX_JUSTIFICATION_CHOICES, blank=True)
    rule_rego_vex_justification = CharField(
        max_length=64, choices=VEX_Justification.VEX_JUSTIFICATION_CHOICES, blank=True
    )
    assessment_vex_justification = CharField(
        max_length=64, choices=VEX_Justification.VEX_JUSTIFICATION_CHOICES, blank=True
    )

    current_vex_remediations = JSONField(blank=True, null=True)
    vex_vex_remediations = JSONField(blank=True, null=True)
    rule_vex_remediations = JSONField(blank=True, null=True)
    rule_rego_vex_remediations = JSONField(blank=True, null=True)
    assessment_vex_remediations = JSONField(blank=True, null=True)

    vex_statement = ForeignKey(
        "vex.VEX_Statement",
        related_name="vex_statements",
        blank=True,
        null=True,
        on_delete=SET_NULL,
    )

    risk_acceptance_expiry_date = DateField(null=True)

    update_impact_score = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])
    fix_available = BooleanField(null=True)

    class Meta:
        indexes = [
            Index(fields=["product", "branch"]),
            Index(fields=["title"]),
            Index(fields=["current_severity"]),
            Index(fields=["numerical_severity"]),
            Index(fields=["current_status"]),
            Index(fields=["current_priority"]),
            Index(fields=["vulnerability_id"]),
            Index(fields=["origin_component_name_version"]),
            Index(fields=["origin_component_purl"]),
            Index(fields=["origin_component_cyclonedx_bom_link"]),
            Index(fields=["origin_docker_image_name_tag_short"]),
            Index(fields=["origin_endpoint_hostname"]),
            Index(fields=["origin_source_file"]),
            Index(fields=["origin_cloud_qualified_resource"]),
            Index(fields=["origin_kubernetes_qualified_resource"]),
            Index(fields=["last_observation_log"]),
            Index(fields=["last_assessment"]),
            Index(fields=["epss_score"]),
            Index(fields=["scanner"]),
            Index(fields=["update_impact_score"]),
        ]

    def __str__(self) -> str:
        return f"{self.product} / {self.title}"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)

        self.unsaved_references: list[str] = []
        self.unsaved_evidences: list[list[str]] = []


class Observation_Log(Model):
    observation = ForeignKey(Observation, related_name="observation_logs", on_delete=CASCADE)
    user = ForeignKey("access_control.User", related_name="observation_logs", on_delete=PROTECT)
    severity = CharField(max_length=12, choices=Severity.SEVERITY_CHOICES, blank=True)
    status = CharField(max_length=16, choices=Status.STATUS_CHOICES, blank=True)
    priority = IntegerField(validators=[MinValueValidator(1), MaxValueValidator(99)], null=True)
    priority_changed = BooleanField(default=False)
    comment = TextField(max_length=4096)
    created = DateTimeField(auto_now_add=True)
    vex_justification = CharField(max_length=64, choices=VEX_Justification.VEX_JUSTIFICATION_CHOICES, blank=True)
    vex_remediations = JSONField(blank=True, null=True)
    assessment_status = CharField(
        max_length=20,
        choices=Assessment_Status.ASSESSMENT_STATUS_CHOICES,
        default=Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED,
    )
    rejection_remark = TextField(max_length=4096, blank=True)
    approval_date = DateTimeField(null=True)
    approval_user = ForeignKey(
        "access_control.User",
        related_name="observation_logs_approver",
        on_delete=PROTECT,
        null=True,
    )
    general_rule = ForeignKey(
        "rules.Rule",
        related_name="observation_log_general_rules",
        blank=True,
        null=True,
        on_delete=SET_NULL,
    )
    product_rule = ForeignKey(
        "rules.Rule",
        related_name="observation_log_product_rules",
        blank=True,
        null=True,
        on_delete=SET_NULL,
    )
    general_rule_rego = ForeignKey(
        "rules.Rule",
        related_name="observation_log_general_rules_rego",
        blank=True,
        null=True,
        on_delete=SET_NULL,
    )
    product_rule_rego = ForeignKey(
        "rules.Rule",
        related_name="observation_log_product_rules_rego",
        blank=True,
        null=True,
        on_delete=SET_NULL,
    )
    vex_statement = ForeignKey(
        "vex.VEX_Statement",
        related_name="observation_log_vex_statements",
        blank=True,
        null=True,
        on_delete=SET_NULL,
    )
    risk_acceptance_expiry_date = DateField(null=True)

    propagated_from = ForeignKey("core.Observation_Log", blank=True, null=True, on_delete=SET_NULL)

    class Meta:
        indexes = [
            Index(fields=["observation", "-created"]),
            Index(fields=["-created"]),
            Index(fields=["assessment_status"]),
        ]
        ordering = ["observation", "-created"]


class Evidence(Model):
    observation = ForeignKey(Observation, related_name="evidences", on_delete=CASCADE)
    name = CharField(max_length=255)
    evidence = TextField()

    class Meta:
        indexes = [
            Index(fields=["name"]),
        ]


class Reference(Model):
    observation = ForeignKey(Observation, related_name="references", on_delete=CASCADE)
    url = TextField(max_length=2048)


class Potential_Duplicate(Model):
    POTENTIAL_DUPLICATE_TYPE_COMPONENT = "Component"
    POTENTIAL_DUPLICATE_TYPE_SOURCE = "Source"

    POTENTIAL_DUPLICATE_TYPES = [
        (POTENTIAL_DUPLICATE_TYPE_COMPONENT, POTENTIAL_DUPLICATE_TYPE_COMPONENT),
        (POTENTIAL_DUPLICATE_TYPE_SOURCE, POTENTIAL_DUPLICATE_TYPE_SOURCE),
    ]

    observation = ForeignKey(Observation, related_name="potential_duplicates", on_delete=CASCADE)
    potential_duplicate_observation = ForeignKey(Observation, on_delete=CASCADE)
    type = CharField(max_length=12, choices=POTENTIAL_DUPLICATE_TYPES)

    class Meta:
        unique_together = (
            "observation",
            "potential_duplicate_observation",
        )
