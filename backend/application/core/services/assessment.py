import re
from datetime import date
from typing import Optional

from django.db.models import Q
from django.db.models.query import QuerySet
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from application.access_control.services.current_user import get_current_user
from application.audit_trail.services.audit_trail import create_approval_audit_event
from application.audit_trail.types import Audit_Object_Type
from application.core.models import Branch, Observation, Observation_Log, Product
from application.core.services.assessment_approver import (
    user_is_allowed_assessment_approver,
)
from application.core.services.observation import (
    get_current_priority,
    get_current_severity,
    get_current_status,
    get_current_vex_justification,
    get_current_vex_remediations,
)
from application.core.services.observation_log import create_observation_log
from application.core.services.risk_acceptance_expiry import (
    calculate_risk_acceptance_expiry_date,
)
from application.core.services.security_gate import check_security_gate
from application.core.types import (
    Assessment_Status,
    Observation_Log_Comment,
    Status,
)
from application.issue_tracker.services.issue_tracker import (
    push_observation_to_issue_tracker,
)
from application.notifications.services.send_notifications_assessment_approval import (
    send_assessment_approval_notification,
    send_assessment_approval_receipt_notification,
)
from application.notifications.services.send_notifications_observation import (
    send_observation_notification,
)
from application.notifications.services.send_notifications_observation_review import (
    send_observation_review_notification,
)
from application.notifications.services.send_notifications_observation_title import (
    send_observation_title_notification,
)
from application.notifications.services.webhook_events import (
    emit_assessment_event,
    emit_observation_event,
)
from application.notifications.types import Webhook_Event_Type
from application.rules.services.rule_engine import Rule_Engine


def save_assessment(  # pylint: disable=too-many-arguments, too-many-locals
    *,
    observation: Observation,
    new_severity: Optional[str],
    new_status: Optional[str],
    new_priority: Optional[int],
    new_priority_changed: bool,
    comment: str,
    new_vex_justification: Optional[str],
    new_vex_remediations: Optional[str],
    new_risk_acceptance_expiry_date: Optional[date],
    propagated_from: Optional[Observation_Log] = None,
    rule_engine: Optional[Rule_Engine] = None,
    defer_security_gate: bool = False,
) -> None:

    log_severity = new_severity if new_severity and new_severity != observation.current_severity else ""
    log_status = new_status if new_status and new_status != observation.current_status else ""
    log_priority_changed = _priority_is_changed(observation, new_priority, new_priority_changed)
    log_priority = new_priority if log_priority_changed else None
    log_vex_justification = (
        new_vex_justification
        if new_vex_justification and new_vex_justification != observation.current_vex_justification
        else ""
    )
    log_vex_remediations = (
        new_vex_remediations
        if new_vex_remediations and new_vex_remediations != observation.current_vex_remediations
        else None
    )
    log_risk_acceptance_expiry_date = (
        new_risk_acceptance_expiry_date
        if new_risk_acceptance_expiry_date
        and new_risk_acceptance_expiry_date != observation.risk_acceptance_expiry_date
        else None
    )
    # Removing the expiry date makes the risk acceptance unlimited, which is a change as well
    risk_acceptance_expiry_date_removed = (
        not new_risk_acceptance_expiry_date and observation.risk_acceptance_expiry_date is not None
    )

    assessment_status = (
        Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL
        if _get_assessments_need_approval(observation.product)
        and not propagated_from
        and (
            (log_severity and log_severity != observation.current_severity)
            or (log_status and log_status != observation.current_status and new_status != Status.STATUS_IN_REVIEW)
            or log_priority_changed
            or (log_vex_justification and log_vex_justification != observation.current_vex_justification)
            or (log_vex_remediations and log_vex_remediations != observation.current_vex_remediations)
            or (
                (log_risk_acceptance_expiry_date or risk_acceptance_expiry_date_removed)
                and (new_status or observation.current_status) == Status.STATUS_RISK_ACCEPTED
            )
        )
        else Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED
    )

    # An expiry reopens the observation, also on the branches it is propagated to
    observation.last_assessment = (
        None if comment == Observation_Log_Comment.COMMENT_RISK_ACCEPTANCE_EXPIRED else timezone.now()
    )

    if assessment_status in (
        Assessment_Status.ASSESSMENT_STATUS_APPROVED,
        Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED,
    ):
        _update_observation(
            observation=observation,
            new_severity=new_severity,
            new_status=new_status,
            new_priority=new_priority,
            new_priority_changed=new_priority_changed,
            new_vex_justification=new_vex_justification,
            new_vex_remediations=new_vex_remediations,
            new_risk_acceptance_expiry_date=new_risk_acceptance_expiry_date,
        )

        observation_log = create_observation_log(
            observation=observation,
            severity=log_severity,
            status=log_status,
            priority=log_priority,
            priority_changed=log_priority_changed,
            comment=comment,
            vex_justification=log_vex_justification,
            vex_remediations=log_vex_remediations,
            assessment_status=assessment_status,
            risk_acceptance_expiry_date=log_risk_acceptance_expiry_date,
            propagated_from=propagated_from,
        )

        if not rule_engine:
            rule_engine = Rule_Engine(observation.product)
        rule_engine.apply_rules_for_observation(observation)

        if not defer_security_gate:
            check_security_gate(observation.product)
        push_observation_to_issue_tracker(observation, get_current_user())
        if not propagated_from:
            propagate_assessment(observation_log, defer_security_gate)
    else:
        observation_log = create_observation_log(
            observation=observation,
            severity=log_severity,
            status=log_status,
            priority=log_priority,
            priority_changed=log_priority_changed,
            comment=comment,
            vex_justification=log_vex_justification,
            vex_remediations=log_vex_remediations,
            assessment_status=assessment_status,
            risk_acceptance_expiry_date=log_risk_acceptance_expiry_date,
        )

        send_assessment_approval_notification(observation_log)
        emit_assessment_event(Webhook_Event_Type.ASSESSMENT_APPROVAL_REQUESTED, observation_log)


def _update_observation(  # pylint: disable=too-many-arguments
    *,
    observation: Observation,
    new_severity: Optional[str],
    new_status: Optional[str],
    new_priority: Optional[int],
    new_priority_changed: bool,
    new_vex_justification: Optional[str],
    new_vex_remediations: Optional[str],
    new_risk_acceptance_expiry_date: Optional[date],
) -> None:
    previous_current_severity = observation.current_severity
    previous_assessment_severity = observation.assessment_severity
    if new_severity and new_severity != observation.current_severity:
        observation.assessment_severity = new_severity
        observation.current_severity = get_current_severity(observation)

    previous_current_status = observation.current_status
    previous_assessment_status = observation.assessment_status
    if new_status and new_status != observation.current_status:
        observation.assessment_status = new_status
        observation.current_status = get_current_status(observation)

    previous_current_priority = observation.current_priority
    previous_assessment_priority = observation.assessment_priority
    if _priority_is_changed(observation, new_priority, new_priority_changed):
        observation.assessment_priority = new_priority
        observation.current_priority = get_current_priority(observation)

    previous_current_vex_justification = observation.current_vex_justification
    previous_assessment_vex_justification = observation.assessment_vex_justification
    if new_vex_justification and new_vex_justification != observation.current_vex_justification:
        observation.assessment_vex_justification = new_vex_justification
        observation.current_vex_justification = get_current_vex_justification(observation)

    previous_current_vex_remediations = observation.current_vex_remediations
    previous_assessment_vex_remediations = observation.assessment_vex_remediations
    if new_vex_remediations and new_vex_remediations != observation.current_vex_remediations:
        observation.assessment_vex_remediations = new_vex_remediations
        observation.current_vex_remediations = get_current_vex_remediations(observation)

    previous_risk_acceptance_expiry_date = observation.risk_acceptance_expiry_date
    observation.risk_acceptance_expiry_date = (
        new_risk_acceptance_expiry_date if observation.current_status == Status.STATUS_RISK_ACCEPTED else None
    )

    if (
        previous_current_severity != observation.current_severity  # pylint: disable=too-many-boolean-expressions
        or previous_assessment_severity != observation.assessment_severity
        or previous_current_status != observation.current_status
        or previous_assessment_status != observation.assessment_status
        or previous_current_priority != observation.current_priority
        or previous_assessment_priority != observation.assessment_priority
        or previous_current_vex_justification != observation.current_vex_justification
        or previous_assessment_vex_justification != observation.assessment_vex_justification
        or previous_current_vex_remediations != observation.current_vex_remediations
        or previous_assessment_vex_remediations != observation.assessment_vex_remediations
        or previous_risk_acceptance_expiry_date != observation.risk_acceptance_expiry_date
    ):
        observation.save()


def _priority_is_changed(observation: Observation, new_priority: Optional[int], new_priority_changed: bool) -> bool:
    """Check if an assessment changes the priority of an observation.

    * new_priority_changed is False: the priority is not part of the assessment.
    * new_priority is None: the assessment priority shall be removed, which only is a change if an
      assessment priority is set. The current priority then falls back to a rule priority.
    * otherwise: like severity and status, a new priority only is a change if it differs from the
      current priority.
    """
    if not new_priority_changed:
        return False

    if new_priority is None:
        return observation.assessment_priority is not None

    return new_priority != observation.current_priority


def _get_assessments_need_approval(product: Product) -> bool:
    if product.product_group and product.product_group.assessments_need_approval:
        return True
    return product.assessments_need_approval


def remove_assessment(
    observation: Observation,
    comment: str,
    propagated_from: Optional[Observation_Log] = None,
    propagate: bool = True,
) -> Optional[Observation_Log]:
    if observation.assessment_severity or observation.assessment_status or observation.assessment_priority:
        assessment_origin_id = _get_assessment_origin_id(observation) if propagate and not propagated_from else None

        observation.assessment_severity = ""
        observation.assessment_status = ""
        observation.assessment_priority = None
        observation.assessment_vex_justification = ""
        observation.assessment_vex_remediations = None
        observation.last_assessment = None

        observation.current_severity = get_current_severity(observation)
        previous_status = observation.current_status
        observation.current_status = get_current_status(observation)
        observation.current_priority = get_current_priority(observation)
        observation.current_vex_justification = get_current_vex_justification(observation)
        observation.current_vex_remediations = get_current_vex_remediations(observation)

        if observation.current_status == Status.STATUS_RISK_ACCEPTED:
            if previous_status != Status.STATUS_RISK_ACCEPTED:
                observation.risk_acceptance_expiry_date = calculate_risk_acceptance_expiry_date(observation.product)
        else:
            observation.risk_acceptance_expiry_date = None

        observation_log = create_observation_log(
            observation=observation,
            severity="",
            status="",
            priority=None,
            priority_changed=False,
            comment=comment,
            vex_justification="",
            vex_remediations=None,
            assessment_status=Assessment_Status.ASSESSMENT_STATUS_REMOVED,
            risk_acceptance_expiry_date=observation.risk_acceptance_expiry_date,
            propagated_from=propagated_from,
        )

        check_security_gate(observation.product)
        push_observation_to_issue_tracker(observation, get_current_user())

        if assessment_origin_id:
            propagate_assessment_removal(observation_log, assessment_origin_id)

        return observation_log

    return None


def assessment_approval(  # pylint: disable=too-many-positional-arguments
    observation_log: Observation_Log,
    assessment_status: str,
    rejection_remark: Optional[str],
    observation_log_comment: Optional[str],
    observation_log_vex_justification: Optional[str],
    observation_log_vex_remediations: Optional[list[dict]],
    defer_security_gate: bool = False,
) -> None:
    if observation_log.assessment_status != Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL:
        raise ValidationError("Observation log does not need approval")

    approval_user = get_current_user()
    product = observation_log.observation.product
    if observation_log.user == approval_user:
        raise ValidationError("Users cannot approve their own assessment")

    if not user_is_allowed_assessment_approver(product, approval_user):
        raise ValidationError("User is not an allowed approver for this product")

    edits = {}
    if assessment_status == Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS:
        for field_name, value in (
            ("comment", observation_log_comment),
            ("vex_justification", observation_log_vex_justification),
            ("vex_remediations", observation_log_vex_remediations),
        ):
            if value and value != getattr(observation_log, field_name):
                edits[field_name] = {"old": getattr(observation_log, field_name), "new": value}
                setattr(observation_log, field_name, value)
        observation_log.save()

    if assessment_status in (
        Assessment_Status.ASSESSMENT_STATUS_APPROVED,
        Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
        Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED,
    ):
        previous_status = observation_log.observation.current_status

        _update_observation(
            observation=observation_log.observation,
            new_severity=observation_log.severity,
            new_status=observation_log.status,
            new_priority=observation_log.priority,
            new_priority_changed=observation_log.priority_changed,
            new_vex_justification=observation_log.vex_justification,
            new_vex_remediations=observation_log.vex_remediations,
            new_risk_acceptance_expiry_date=observation_log.risk_acceptance_expiry_date,
        )
        # The approval applies the assessment without a new observation log, which would mark the product as changed
        product.last_observation_change = timezone.now()
        product.save()

        if not defer_security_gate:
            check_security_gate(observation_log.observation.product)
        push_observation_to_issue_tracker(observation_log.observation, get_current_user())

        send_observation_notification(observation_log.observation)
        send_observation_title_notification(observation_log.observation)

        # The approval applies the status without writing a new observation log
        if (
            previous_status != Status.STATUS_IN_REVIEW
            and observation_log.observation.current_status == Status.STATUS_IN_REVIEW
        ):
            send_observation_review_notification(observation_log.observation)
            emit_observation_event(Webhook_Event_Type.OBSERVATION_REVIEW_REQUESTED, observation_log.observation)

        propagate_assessment(observation_log, defer_security_gate)

    observation_log.approval_user = approval_user
    observation_log.rejection_remark = rejection_remark if rejection_remark else ""
    observation_log.approval_date = timezone.now()
    observation_log.assessment_status = assessment_status
    observation_log.save()

    create_approval_audit_event(
        product,
        Audit_Object_Type.ASSESSMENT,
        observation_log.observation.pk,
        observation_log.observation.title,
        assessment_status,
        rejection_remark,
        edits,
    )

    send_assessment_approval_receipt_notification(observation_log)
    emit_assessment_event(Webhook_Event_Type.ASSESSMENT_APPROVAL_DECIDED, observation_log)


def propagate_assessment(observation_log: Observation_Log, defer_security_gate: bool = False) -> None:
    for target_observation in _get_propagation_targets(observation_log.observation):
        save_assessment(
            observation=target_observation,
            new_severity=observation_log.severity,
            new_status=observation_log.status,
            new_priority=observation_log.priority,
            new_priority_changed=observation_log.priority_changed,
            comment=observation_log.comment,
            new_vex_justification=observation_log.vex_justification,
            new_vex_remediations=observation_log.vex_remediations,
            new_risk_acceptance_expiry_date=observation_log.risk_acceptance_expiry_date,
            propagated_from=observation_log,
            defer_security_gate=defer_security_gate,
        )


def propagate_assessment_removal(observation_log: Observation_Log, assessment_origin_id: int) -> None:
    for target_observation in _get_propagation_targets(observation_log.observation, removal=True):
        # targets that have been assessed independently keep their assessment
        if _get_assessment_origin_id(target_observation) == assessment_origin_id:
            remove_assessment(target_observation, observation_log.comment, propagated_from=observation_log)


def _get_assessment_origin_id(observation: Observation) -> Optional[int]:
    observation_log = _get_manual_assessment_logs().filter(observation=observation).order_by("-created").first()
    if not observation_log or observation_log.assessment_status == Assessment_Status.ASSESSMENT_STATUS_REMOVED:
        return None
    return observation_log.propagated_from_id or observation_log.pk


def _get_manual_assessment_logs() -> QuerySet[Observation_Log]:
    # a removal changes neither severity nor status, but it ends the assessment it removes
    return (
        Observation_Log.objects.filter(
            general_rule__isnull=True,
            general_rule_rego__isnull=True,
            product_rule__isnull=True,
            product_rule_rego__isnull=True,
            vex_statement__isnull=True,
            assessment_status__in=(
                Assessment_Status.ASSESSMENT_STATUS_APPROVED,
                Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
                Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED,
                Assessment_Status.ASSESSMENT_STATUS_REMOVED,
            ),
        )
        .exclude(~Q(assessment_status=Assessment_Status.ASSESSMENT_STATUS_REMOVED), severity="", status="")
        .exclude(comment__in=Observation_Log_Comment.AUTOMATED_COMMENTS)
    )


def _get_propagation_targets(observation: Observation, removal: bool = False) -> QuerySet[Observation]:
    if not observation.branch or not _has_propagation_identity(observation):
        return Observation.objects.none()

    propagate_branches_product_group = (
        _get_product_group_propagate_branches(observation)
        if observation.product.product_group and _propagation_active(observation.product.product_group, removal)
        else []
    )
    propagate_branches_product = (
        _get_product_propagate_branches(observation) if _propagation_active(observation.product, removal) else []
    )
    propagate_branches = propagate_branches_product_group + propagate_branches_product
    if not propagate_branches:
        return Observation.objects.none()

    compiled_branches = _get_compiled_branches(observation, propagate_branches)
    branches = [
        branch
        for branch in Branch.objects.filter(product=observation.product).exclude(id=observation.branch.pk)
        if any(compiled_branch.match(branch.name) for compiled_branch in compiled_branches)
    ]

    return Observation.objects.filter(
        product=observation.product,
        branch__in=branches,
        **_get_propagation_filters(observation),
    )


def set_propagated_assessment_for_new_observation(observation: Observation) -> None:
    if not observation.branch or not _has_propagation_identity(observation):
        return

    propagate_branches = []
    propagate_branches_product_group = (
        _get_product_group_propagate_branches(observation)
        if observation.product.product_group and observation.product.product_group.propagate_branches_new_observation
        else []
    )
    propagate_branches_product = (
        _get_product_propagate_branches(observation) if observation.product.propagate_branches_new_observation else []
    )
    propagate_branches = propagate_branches_product_group + propagate_branches_product
    if not propagate_branches:
        return

    compiled_branches = _get_compiled_branches(observation, propagate_branches)

    observation_logs = (
        _get_manual_assessment_logs()
        .filter(
            observation__product=observation.product,
            observation__branch__isnull=False,
            propagated_from__isnull=True,
            **_get_propagation_filters(observation, prefix="observation__"),
        )
        .exclude(observation__branch=observation.branch)
        .select_related("observation__branch")
        .order_by("observation__branch", "-created")
    )

    newest_observation_logs_per_branch: dict[str, Observation_Log] = {}
    for observation_log in observation_logs:
        branch_name = observation_log.observation.branch.name  # type: ignore[union-attr]
        if branch_name not in newest_observation_logs_per_branch:
            newest_observation_logs_per_branch[branch_name] = observation_log

    newest_observation_log: Optional[Observation_Log] = None
    for branch_name, observation_log in newest_observation_logs_per_branch.items():
        branch_matches = any(compiled_branch.match(branch_name) for compiled_branch in compiled_branches)
        if branch_matches and (
            newest_observation_log is None or observation_log.created > newest_observation_log.created
        ):
            newest_observation_log = observation_log

    if (
        newest_observation_log
        and newest_observation_log.assessment_status != Assessment_Status.ASSESSMENT_STATUS_REMOVED
    ):
        save_assessment(
            observation=observation,
            new_severity=newest_observation_log.severity,
            new_status=newest_observation_log.status,
            new_priority=newest_observation_log.priority,
            new_priority_changed=newest_observation_log.priority_changed,
            comment=newest_observation_log.comment,
            new_vex_justification=newest_observation_log.vex_justification,
            new_vex_remediations=newest_observation_log.vex_remediations,
            new_risk_acceptance_expiry_date=newest_observation_log.risk_acceptance_expiry_date,
            propagated_from=newest_observation_log,
            # The import checks the security gate at the end, in between the observations are incomplete
            defer_security_gate=True,
        )


def _has_propagation_identity(observation: Observation) -> bool:
    return bool(observation.origin_component_name_version or observation.origin_source_file)


def _get_propagation_filters(observation: Observation, prefix: str = "") -> dict:
    return {
        f"{prefix}title": observation.title,
        f"{prefix}origin_component_name_version": observation.origin_component_name_version,
        f"{prefix}origin_source_file": observation.origin_source_file,
        f"{prefix}origin_source_line_start": observation.origin_source_line_start,
        f"{prefix}origin_source_line_end": observation.origin_source_line_end,
    }


def _get_product_group_propagate_branches(observation: Observation) -> list:
    return (
        list(observation.product.product_group.propagate_branches)
        if observation.product.product_group and observation.product.product_group.propagate_branches
        else []
    )


def _get_product_propagate_branches(observation: Observation) -> list:
    return list(observation.product.propagate_branches) if observation.product.propagate_branches else []


def _propagation_active(product: Product, removal: bool) -> bool:
    # copies can come from both directions, so a removal has to reach both
    return product.propagate_branches_new_assessment or (removal and product.propagate_branches_new_observation)


def _get_compiled_branches(observation: Observation, propagate_branches: list) -> set[re.Pattern]:
    compiled_branches: set[re.Pattern] = set()
    for propagate_branch in propagate_branches:
        propagate_to = propagate_branch.get("propagate_to")
        if re.match(propagate_to, observation.branch.name):  # type: ignore[union-attr]
            compiled_branches.add(re.compile(propagate_to))
    return compiled_branches
