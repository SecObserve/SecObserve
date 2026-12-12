from typing import Optional

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from application.access_control.services.current_user import get_current_user
from application.audit_trail.services.audit_trail import create_approval_audit_event
from application.audit_trail.types import Audit_Object_Type
from application.notifications.services.send_notifications_product_rule_approval import (
    send_product_rule_approval_receipt_notification,
)
from application.notifications.services.webhook_events import emit_rule_event
from application.notifications.types import Webhook_Event_Type
from application.rules.models import Rule
from application.rules.types import Rule_Status


def rule_approval(rule: Rule, approval_status: str, rejection_remark: Optional[str]) -> None:
    if rule.approval_status != Rule_Status.RULE_STATUS_NEEDS_APPROVAL:
        raise ValidationError("Rule does not need approval")

    approval_user = get_current_user()
    if rule.user == approval_user:
        raise ValidationError("Users cannot approve the rules they created/modified")

    rule.approval_status = approval_status
    rule.approval_user = approval_user
    rule.rejection_remark = rejection_remark if rejection_remark else ""
    rule.approval_date = timezone.now()
    rule.save()

    create_approval_audit_event(
        rule.product,
        Audit_Object_Type.PRODUCT_RULE if rule.product else Audit_Object_Type.GENERAL_RULE,
        rule.pk,
        rule.name,
        approval_status,
        rejection_remark,
    )

    send_product_rule_approval_receipt_notification(rule)
    emit_rule_event(Webhook_Event_Type.RULE_APPROVAL_DECIDED, rule)
