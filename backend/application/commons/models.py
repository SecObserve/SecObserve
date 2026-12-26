from decimal import Decimal
from typing import Any

from dirtyfields import DirtyFieldsMixin
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import (
    BooleanField,
    CharField,
    DecimalField,
    IntegerField,
    JSONField,
    Model,
    TextField,
)
from encrypted_model_fields.fields import EncryptedCharField

from application.commons.services.request_cache import cache_for_request
from application.commons.types import Date_Format_Choices, VEX_Justification_Styles
from application.core.types import Severity
from application.import_observations.types import Parser_Type


class Settings(Model, DirtyFieldsMixin):
    security_gate_active = BooleanField(default=True, help_text="Is the security gate activated?")
    security_gate_threshold_critical = IntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Number of critical observations that must not be exceeded",
    )
    security_gate_threshold_high = IntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Number of high observations that must not be exceeded",
    )
    security_gate_threshold_medium = IntegerField(
        default=99999,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Number of medium observations that must not be exceeded",
    )
    security_gate_threshold_low = IntegerField(
        default=99999,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Number of low observations that must not be exceeded",
    )
    security_gate_threshold_none = IntegerField(
        default=99999,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Number of none observations that must not be exceeded",
    )
    security_gate_threshold_unknown = IntegerField(
        default=99999,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Number of unknown observations that must not be exceeded",
    )
    security_gate_priority_thresholds = JSONField(
        default=list,
        blank=True,
        help_text="Thresholds per priority as a list of {priority, threshold}, "
        "applied in addition to the thresholds per severity",
    )

    jwt_validity_duration_user = IntegerField(
        default=168,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Validity duration of JWT tokens for regular users in hours",
    )
    jwt_validity_duration_superuser = IntegerField(
        default=24,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Validity duration of JWT tokens for superusers in hours",
    )
    internal_users = CharField(
        max_length=255,
        blank=True,
        help_text="Comma separated list of email regular expressions to identify internal users",
    )

    base_url_frontend = CharField(
        max_length=255,
        default="",
        help_text="Base URL of the frontend, used to set links in notifications correctly",
    )

    date_format = CharField(
        max_length=16,
        choices=Date_Format_Choices.DATE_FORMAT_CHOICES,
        default=Date_Format_Choices.DATE_FORMAT_BROWSER,
        help_text="Format to display dates and times in the frontend",
    )

    exception_ms_teams_webhook = TextField(
        max_length=2048,
        blank=True,
        help_text="MS Teams webhook to send exception notifications",
    )
    exception_slack_webhook = TextField(
        max_length=2048,
        blank=True,
        help_text="Slack webhook to send exception notifications",
    )
    exception_rate_limit = IntegerField(
        default=3600,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Timedelta in seconds when to send the same exception the next time",
    )
    email_from = CharField(
        max_length=255,
        blank=True,
        help_text="From address for sending email notifications",
    )
    exception_email_to = CharField(
        max_length=255,
        blank=True,
        help_text="Comma separated email addresses to send exception notifications",
    )

    observation_title_notification_ms_teams_webhook = TextField(max_length=2048, blank=True)
    observation_title_notification_slack_webhook = TextField(max_length=2048, blank=True)
    observation_title_notification_email_to = CharField(max_length=255, blank=True)
    observation_title_notification_min_severity = CharField(
        max_length=12, choices=Severity.SEVERITY_CHOICES, blank=True
    )
    observation_title_notification_statuses = CharField(max_length=255, blank=True)
    observation_title_notification_min_priority = IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(99)], null=True
    )
    observation_title_notification_parser_type = CharField(max_length=16, choices=Parser_Type.TYPE_CHOICES, blank=True)
    member_added_notification_all_users = BooleanField(
        default=False, help_text="Email every user who is added as a member, without their opt-in"
    )

    background_product_metrics_interval_minutes = IntegerField(
        default=5,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Calculate product metrics every x minutes",
    )
    background_epss_import_crontab_minute = IntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(59)],
        help_text="Minute crontab expression for EPSS import",
    )
    background_epss_import_crontab_hour = IntegerField(
        default=3,
        validators=[MinValueValidator(0), MaxValueValidator(23)],
        help_text="Hour crontab expression for EPSS import (UTC)",
    )

    branch_housekeeping_crontab_minute = IntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(59)],
        help_text="Minute crontab expression for branch housekeeping",
    )
    branch_housekeeping_crontab_hour = IntegerField(
        default=2,
        validators=[MinValueValidator(0), MaxValueValidator(23)],
        help_text="Hour crontab expression for branch housekeeping (UTC)",
    )
    branch_housekeeping_active = BooleanField(default=True, help_text="Delete inactive branches")
    branch_housekeeping_keep_inactive_days = IntegerField(
        default=30,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Days before incative branches and their observations are deleted",
    )
    branch_housekeeping_exempt_branches = CharField(
        max_length=255,
        blank=True,
        help_text="Regular expression which branches to exempt from deletion",
    )
    branch_housekeeping_automatic_scans_keep_active = BooleanField(
        default=True, help_text="Automatic OSV and VulnerableCode scans keep branches active"
    )

    feature_vex = BooleanField(default=False, help_text="Export and import VEX documents in various formats")
    vex_justification_style = CharField(
        max_length=16,
        choices=VEX_Justification_Styles.STYLE_CHOICES,
        default=VEX_Justification_Styles.STYLE_CSAF_OPENVEX,
    )

    feature_disable_user_login = BooleanField(default=False, help_text="Disable user login")
    feature_general_rules_need_approval = BooleanField(default=False, help_text="General rules need approval")

    risk_acceptance_expiry_days = IntegerField(
        default=30,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Days before risk acceptance expires, 0 means no expiry",
    )
    risk_acceptance_expiry_crontab_minute = IntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(59)],
        help_text="Minute crontab expression for checking risk acceptance expiry",
    )
    risk_acceptance_expiry_crontab_hour = IntegerField(
        default=1,
        validators=[MinValueValidator(0), MaxValueValidator(23)],
        help_text="Hour crontab expression for checking risk acceptance expiry (UTC)",
    )

    feature_automatic_api_import = BooleanField(default=True, help_text="Enable automatic API imports")
    api_import_crontab_minute = IntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(59)],
        help_text="Minute crontab expression for API imports",
    )
    api_import_crontab_hour = IntegerField(
        default=4,
        validators=[MinValueValidator(0), MaxValueValidator(23)],
        help_text="Hour crontab expression for API imports (UTC)",
    )

    password_validator_minimum_length = IntegerField(
        default=8,
        validators=[MinValueValidator(1), MaxValueValidator(4096)],
        help_text="Validates that the password is of a minimum length.",
    )
    password_validator_attribute_similarity = BooleanField(
        default=True,
        help_text="Validates that the password is sufficiently different from certain attributes of the user.",
    )
    password_validator_common_passwords = BooleanField(
        default=True, help_text="Validates that the password is not a common password."
    )
    password_validator_not_numeric = BooleanField(
        default=True, help_text="Validate that the password is not entirely numeric."
    )

    feature_license_management = BooleanField(default=True, help_text="Enable license management")
    license_import_crontab_minute = IntegerField(
        default=30,
        validators=[MinValueValidator(0), MaxValueValidator(59)],
        help_text="Minute crontab expression for importing licenses",
    )
    license_import_crontab_hour = IntegerField(
        default=1,
        validators=[MinValueValidator(0), MaxValueValidator(23)],
        help_text="Hour crontab expression for importing licenses (UTC)",
    )
    feature_automatic_osv_scanning = BooleanField(default=True, help_text="Enable automatic OSV scanning")
    feature_automatic_osv_delta_scanning = BooleanField(
        default=False, help_text="Enable hourly OSV scanning of products with changed vulnerabilities"
    )
    feature_automatic_vulnerablecode_scanning = BooleanField(
        default=False, help_text="Enable automatic VulnerableCode scanning"
    )
    vulnerablecode_base_url = CharField(
        max_length=255,
        blank=True,
        help_text="Base URL of the VulnerableCode instance",
    )
    vulnerablecode_api_key = EncryptedCharField(max_length=255, blank=True)  # nosemgrep
    # We treat EncryptedCharField as a regular CharField
    vulnerablecode_cache_ttl_hours = IntegerField(
        default=23,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Time to live for VulnerableCode cache in hours",
    )
    internal_components = TextField(
        max_length=2048,
        blank=True,
        help_text="Regular expressions for purls of internal components, one per line, "
        "which are not sent to OSV and VulnerableCode",
    )
    feature_scancodeio_integration = BooleanField(default=False, help_text="Enable ScanCode.io integration")
    scancodeio_base_url = CharField(
        max_length=255,
        blank=True,
        help_text="Base URL of the ScanCode.io instance",
    )
    scancodeio_api_key = EncryptedCharField(max_length=255, blank=True)  # nosemgrep
    # We treat EncryptedCharField as a regular CharField
    scancodeio_webhook_base_url = CharField(
        max_length=255,
        blank=True,
        help_text="Base URL of SecObserve as reached by ScanCode.io, used for webhooks",
    )
    feature_exploit_information = BooleanField(default=True, help_text="Enable CVSS enrichment")
    exploit_information_max_age_years = IntegerField(
        default=10,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Maximum age of CVEs for enrichment in years",
    )
    feature_apply_rules_after_epss_import = BooleanField(
        default=False, help_text="Apply rules again after the EPSS and cvss-bt import"
    )
    apply_rules_epss_step = DecimalField(
        max_digits=6,
        decimal_places=3,
        default=Decimal(1),
        validators=[MinValueValidator(Decimal("0.001")), MaxValueValidator(Decimal(100))],
        help_text="Steps of the EPSS score and percentile in percentage points; crossing one applies the rules again",
    )
    rule_refresh_cycle_days = IntegerField(
        default=7,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Days of the rule refresh cycle after the EPSS import; every observation is refreshed at least "
        "once every N days, 0 switches the refresh cycle off",
    )
    periodic_task_max_entries = IntegerField(
        default=10,
        validators=[MinValueValidator(1), MaxValueValidator(999999)],
        help_text="Maximum number of entries to keep per periodic task",
    )

    oidc_clock_skew = IntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Time margin in seconds for checks of issued at, not before and expiration of OIDC tokens",
    )
    oidc_strict_audience = BooleanField(
        default=True,
        help_text="Require the audience claim of OIDC tokens to be a single string matching the client id",
    )
    oidc_api_token_max_authentication_age = IntegerField(
        default=5,
        validators=[MinValueValidator(0), MaxValueValidator(999999)],
        help_text="Maximum age in minutes of the OIDC authentication to create or revoke a user API token, "
        "0 disables the check",
    )

    observation_count_from_metrics = BooleanField(default=False)

    feature_cross_scanner_deduplication = BooleanField(default=False)
    feature_show_product_header_chips = BooleanField(default=False)
    feature_email_invitations = BooleanField(default=False, help_text="Enable email invitations")
    feature_audit_trail = BooleanField(default=True, help_text="Enable audit trail")
    audit_trail_retention_months = IntegerField(
        default=0,
        # A cutoff far beyond 100 years would fall before year 1 and raise an OverflowError
        validators=[MinValueValidator(0), MaxValueValidator(1200)],
        help_text="Months before audit events are deleted, 0 means keep forever",
    )
    feature_uploaded_file_archive = BooleanField(
        default=False, help_text="Keep the original files of uploads in the object storage"
    )
    uploaded_file_retention_months = IntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(1200)],
        help_text="Months before uploaded files are deleted from the archive, 0 means keep forever",
    )
    uploaded_file_local_copy_days = IntegerField(
        default=7,
        validators=[MinValueValidator(1), MaxValueValidator(99)],
        help_text="Days an uploaded file is kept locally and its transfer is retried while the storage fails",
    )
    feature_crypto_assets = BooleanField(default=True, help_text="Enable crypto assets")
    # Only set by the management command full_text_search, which creates and drops the indexes as well
    feature_full_text_search = BooleanField(default=False)

    def save(self, *args: Any, **kwargs: Any) -> None:
        """
        Save object to the database. Removes all other entries if there
        are any.
        """
        self.__class__.objects.exclude(id=self.pk).delete()
        super().save(*args, **kwargs)

    @classmethod
    @cache_for_request
    def load(cls) -> "Settings":
        """
        Load object from the database. Failing that, create a new empty
        (default) instance of the object and return it (without saving it
        to the database).
        """
        try:
            return cls.objects.get()
        except cls.DoesNotExist:
            return cls()
