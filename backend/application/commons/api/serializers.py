import os
import re
from typing import Any
from urllib.parse import urlsplit

from rest_framework.exceptions import ValidationError
from rest_framework.serializers import (
    CharField,
    IntegerField,
    ListField,
    ModelSerializer,
    Serializer,
    SerializerMethodField,
)

from application.commons.models import Settings
from application.commons.services.security_gate_priority_thresholds import (
    normalize_security_gate_priority_thresholds,
)
from application.core.types import Status


class VersionSerializer(Serializer):
    version = CharField(max_length=200)


class StatusSettingsSerializer(Serializer):
    features = ListField(child=CharField(), min_length=0, max_length=200, required=True)
    risk_acceptance_expiry_days = IntegerField()
    vex_justification_style = CharField()
    background_tasks_time_zone = CharField()
    date_format = CharField()


SCANCODEIO_REQUIRED_SETTINGS = {
    "scancodeio_base_url": "ScanCode.io base URL",
    "scancodeio_api_key": "ScanCode.io API key",
    "scancodeio_webhook_base_url": "SecObserve URL for ScanCode.io webhooks",
}

BASE_URL_MESSAGE = "Enter an http(s) URL without credentials, query or fragment."


def _validate_base_url(value: str) -> str:
    # URLValidator is not used, because it rejects host names without a domain like http://nginx.
    # Private addresses are allowed, these services normally run in the internal network.
    if not value:
        return value

    try:
        split_url = urlsplit(value)
        _ = split_url.port  # raises a ValueError for an invalid port
    except ValueError as e:
        raise ValidationError(BASE_URL_MESSAGE) from e

    if (
        split_url.scheme not in ("http", "https")
        or not split_url.hostname
        or "@" in split_url.netloc
        or re.search(r"[?#\\\s]", value)
    ):
        raise ValidationError(BASE_URL_MESSAGE)

    return value


def validate_regex(value: str, name: str) -> str:
    # The patterns are compiled during imports and housekeeping, where an invalid one would fail every run
    try:
        re.compile(value)
    except re.error as e:
        raise ValidationError(f"{name} is not a valid regular expression: {e.msg}") from e
    return value


def _oidc_login_restriction_groups_locked() -> bool:
    # The environment variable overrides the setting, so the setting cannot be changed then
    return bool(os.environ.get("OIDC_LOGIN_RESTRICTION_GROUPS"))


class SettingsSerializer(ModelSerializer):
    id = SerializerMethodField()
    oidc_login_restriction_groups_locked = SerializerMethodField()
    observation_title_notification_status_list = ListField(
        child=CharField(),
        required=False,
        allow_empty=True,
    )

    class Meta:
        model = Settings
        exclude = ["observation_title_notification_statuses"]
        # Only set by the management command full_text_search, which creates and drops the indexes as well
        read_only_fields = ["feature_full_text_search"]

    def get_id(self, obj: Settings) -> int:  # pylint: disable=unused-argument
        # obj is needed for the signature but we don't need it
        # The id is hardcoded to 1 because there is only one instance of the Settings model
        return 1

    def get_oidc_login_restriction_groups_locked(self, obj: Settings) -> bool:  # pylint: disable=unused-argument
        # obj is needed for the signature but we don't need it
        return _oidc_login_restriction_groups_locked()

    def validate(self, attrs: dict) -> dict:
        attrs = super().validate(attrs)

        if _oidc_login_restriction_groups_locked() and "oidc_login_restriction_groups" in attrs:
            raise ValidationError(
                {
                    "oidc_login_restriction_groups": (
                        "OIDC login restriction groups is managed by the environment variable "
                        "OIDC_LOGIN_RESTRICTION_GROUPS and cannot be changed in the settings."
                    )
                }
            )

        if self._current_value(attrs, "feature_scancodeio_integration"):
            errors = {
                field: f"{label} is required when the ScanCode.io integration is enabled."
                for field, label in SCANCODEIO_REQUIRED_SETTINGS.items()
                if not self._current_value(attrs, field)
            }
            if errors:
                raise ValidationError(errors)

        self._validate_security_gate_priority_thresholds(attrs)

        return attrs

    def _validate_security_gate_priority_thresholds(self, attrs: dict) -> None:
        try:
            priority_thresholds = normalize_security_gate_priority_thresholds(
                self._current_value(attrs, "security_gate_priority_thresholds")
            )
        except ValueError as error:
            raise ValidationError(str(error)) from error
        if "security_gate_priority_thresholds" in attrs:
            attrs["security_gate_priority_thresholds"] = priority_thresholds

    def _current_value(self, attrs: dict, field: str) -> Any:
        # A partial update doesn't contain all fields, then the stored value is relevant
        if field in attrs:
            return attrs[field]
        return getattr(self.instance, field, None)

    def validate_vulnerablecode_base_url(self, value: str) -> str:
        return _validate_base_url(value)

    def validate_scancodeio_base_url(self, value: str) -> str:
        return _validate_base_url(value)

    def validate_scancodeio_webhook_base_url(self, value: str) -> str:
        return _validate_base_url(value)

    def validate_branch_housekeeping_exempt_branches(self, value: str) -> str:
        return validate_regex(value, "Exempt branches")

    def validate_observation_title_notification_status_list(self, value: list[str]) -> list[str]:
        if not isinstance(value, list):
            raise ValidationError("Status list must be a list of strings")

        invalid_statuses = []
        for status in value:
            if status not in Status.STATUS_LIST:
                invalid_statuses.append(status)

        if invalid_statuses:
            raise ValidationError(f"Invalid statuses: {', '.join(invalid_statuses)}")

        return value

    def to_representation(self, instance: Settings) -> dict[str, Any]:
        data = super().to_representation(instance)

        data["observation_title_notification_status_list"] = (
            instance.observation_title_notification_statuses.split(",")
            if instance.observation_title_notification_statuses
            else []
        )

        return data

    def to_internal_value(self, data: dict) -> dict:
        validated_data = super().to_internal_value(data)

        if "observation_title_notification_status_list" in validated_data:
            statuses = validated_data["observation_title_notification_status_list"]
            if isinstance(statuses, list):
                validated_data["observation_title_notification_statuses"] = ",".join(statuses)

        return validated_data
