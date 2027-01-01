from typing import Any, Optional

from rest_framework.serializers import (
    CharField,
    ChoiceField,
    DateTimeField,
    ListField,
    ModelSerializer,
    Serializer,
    SerializerMethodField,
    ValidationError,
)

from application.commons.api.serializers import validate_regex
from application.commons.services.functions import validate_vex_remediations
from application.core.api.serializers_observation import ObservationListSerializer
from application.core.api.serializers_product import NestedProductSerializer
from application.core.models import Product
from application.notifications.services.send_notifications_product_rule_approval import (
    send_product_rule_approval_notification,
)
from application.notifications.services.webhook_events import emit_rule_event
from application.notifications.types import Webhook_Event_Type
from application.rules.models import Rule
from application.rules.services.rego_validator import validate_rego_module
from application.rules.types import Rule_Status, Rule_Type

# Fields the rule engine matches as regular expressions
REGEX_FIELDS = [
    "title",
    "description_observation",
    "origin_component_name_version",
    "origin_component_purl",
    "origin_docker_image_name_tag",
    "origin_endpoint_url",
    "origin_service_name",
    "origin_source_file",
    "origin_cloud_qualified_resource",
    "origin_kubernetes_qualified_resource",
]


def _validate_regex_fields(attrs: dict) -> None:
    for field in REGEX_FIELDS:
        if attrs.get(field):
            validate_regex(attrs[field], field)


def _validate_rego_module(value: str, rule: Optional[Rule]) -> str:
    # An unchanged module is not validated, so that a broken rule can still be disabled
    if value and not (rule and rule.rego_module == value):
        validate_rego_module(value)
    return value


def _emit_approval_requested(rule: Rule) -> None:
    if rule.approval_status == Rule_Status.RULE_STATUS_NEEDS_APPROVAL:
        emit_rule_event(Webhook_Event_Type.RULE_APPROVAL_REQUESTED, rule)


class GeneralRuleSerializer(ModelSerializer):
    user = CharField(read_only=True)
    approval_status = CharField(read_only=True)
    rejection_remark = CharField(read_only=True)
    approval_date = DateTimeField(read_only=True)
    approval_user = CharField(read_only=True)
    user_full_name = SerializerMethodField()
    approval_user_full_name = SerializerMethodField()

    class Meta:
        model = Rule
        exclude = ["product"]
        # Leading blank lines must be kept, the validation reports line numbers
        extra_kwargs = {"rego_module": {"trim_whitespace": False}}

    def get_user_full_name(self, obj: Rule) -> Optional[str]:
        if obj.user:
            return obj.user.full_name

        return None

    def get_approval_user_full_name(self, obj: Rule) -> Optional[str]:
        if obj.approval_user:
            return obj.approval_user.full_name

        return None

    def validate_description(self, value: str) -> str:
        if not value:
            raise ValidationError("Must be set")

        return value

    def validate_new_vex_remediations(self, value: Any) -> Optional[list[dict]]:
        return validate_vex_remediations(value)

    def validate_rego_module(self, value: str) -> str:
        return _validate_rego_module(value, self.instance)

    def validate(self, attrs: dict) -> dict:
        if attrs.get("type") == Rule_Type.RULE_TYPE_REGO and not attrs.get("rego_module"):
            raise ValidationError("Rego module must be set")

        _validate_regex_fields(attrs)

        return super().validate(attrs)

    def create(self, validated_data: dict) -> Rule:
        rule: Rule = super().create(validated_data)
        _emit_approval_requested(rule)
        return rule

    def update(self, instance: Rule, validated_data: dict) -> Rule:
        instance.approval_status = ""
        rule: Rule = super().update(instance, validated_data)
        _emit_approval_requested(rule)
        return rule


class ProductRuleSerializer(ModelSerializer):
    product_data = NestedProductSerializer(source="product", read_only=True)
    user = CharField(read_only=True)
    approval_status = CharField(read_only=True)
    rejection_remark = CharField(read_only=True)
    approval_date = DateTimeField(read_only=True)
    approval_user = CharField(read_only=True)
    user_full_name = SerializerMethodField()
    approval_user_full_name = SerializerMethodField()

    class Meta:
        model = Rule
        fields = "__all__"
        # Leading blank lines must be kept, the validation reports line numbers
        extra_kwargs = {"rego_module": {"trim_whitespace": False}}

    def get_user_full_name(self, obj: Rule) -> Optional[str]:
        if obj.user:
            return obj.user.full_name

        return None

    def get_approval_user_full_name(self, obj: Rule) -> Optional[str]:
        if obj.approval_user:
            return obj.approval_user.full_name

        return None

    def validate_description(self, value: str) -> str:
        if not value:
            raise ValidationError("Must be set")

        return value

    def validate_product(self, value: Product) -> Product:
        self.instance: Rule
        if self.instance and self.instance.product != value:
            raise ValidationError("Product cannot be changed")

        return value

    def validate_rego_module(self, value: str) -> str:
        return _validate_rego_module(value, self.instance)

    def validate(self, attrs: dict) -> dict:
        if attrs.get("type") == Rule_Type.RULE_TYPE_REGO and not attrs.get("rego_module"):
            raise ValidationError("Rego module must be set")

        _validate_regex_fields(attrs)

        return super().validate(attrs)

    def create(self, validated_data: dict) -> Rule:
        rule: Rule = super().create(validated_data)
        send_product_rule_approval_notification(rule)
        _emit_approval_requested(rule)
        return rule

    def update(self, instance: Rule, validated_data: dict) -> Rule:
        instance.approval_status = ""
        rule: Rule = super().update(instance, validated_data)
        send_product_rule_approval_notification(rule)
        _emit_approval_requested(rule)
        return rule


class RuleApprovalSerializer(Serializer):
    approval_status = ChoiceField(choices=Rule_Status.RULE_STATUS_CHOICES_APPROVAL, required=True)
    rejection_remark = CharField(max_length=4096, required=False, allow_blank=True)

    def validate(self, attrs: dict) -> dict:
        if attrs.get("approval_status") == Rule_Status.RULE_STATUS_APPROVED and attrs.get("rejection_remark"):
            raise ValidationError("Remark for rejection cannot be set with approval")

        if attrs.get("approval_status") == Rule_Status.RULE_STATUS_REJECTED and not attrs.get("rejection_remark"):
            raise ValidationError("Rejection needs a remark")

        return super().validate(attrs)


class SimulationResultSerializer(Serializer):
    results = ListField(child=ObservationListSerializer())
