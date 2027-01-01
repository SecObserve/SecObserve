from datetime import date
from typing import Optional

from django.db.models.query import QuerySet
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from application.access_control.services.current_user import get_current_user
from application.authorization.services.authorization import user_has_permission
from application.authorization.services.roles_permissions import Permissions
from application.core.models import (
    Observation,
    Observation_Log,
    Potential_Duplicate,
    Product,
)
from application.core.queries.observation import get_current_observation_log
from application.core.services.assessment import assessment_approval, save_assessment
from application.core.services.assessment_approver import (
    user_is_allowed_assessment_approver,
)
from application.core.services.potential_duplicates import (
    get_counterpart_ids,
    set_potential_duplicate_both_ways_bulk,
)
from application.core.services.security_gate import (
    check_security_gate,
    check_security_gates,
)
from application.core.types import Assessment_Status, Status
from application.rules.services.rule_engine import Rule_Engine


def observations_bulk_assessment(  # pylint: disable=too-many-arguments
    *,
    product: Optional[Product],
    new_severity: str,
    new_status: str,
    new_priority: Optional[int],
    new_priority_changed: bool,
    comment: str,
    observation_ids: list[int],
    new_vex_justification: str,
    new_vex_remediations: Optional[str],
    new_risk_acceptance_expiry_date: Optional[date],
) -> None:
    rule_engine = Rule_Engine(product) if product else None

    observations = _check_observations(product, observation_ids)
    for observation in observations:
        save_assessment(
            observation=observation,
            new_severity=new_severity,
            new_status=new_status,
            new_priority=new_priority,
            new_priority_changed=new_priority_changed,
            comment=comment,
            new_vex_justification=new_vex_justification,
            new_vex_remediations=new_vex_remediations,
            new_risk_acceptance_expiry_date=new_risk_acceptance_expiry_date,
            propagated_from=None,
            rule_engine=rule_engine,
            defer_security_gate=True,
        )

    check_security_gates(Product.objects.filter(pk__in={observation.product_id for observation in observations}))

    # After the loop, because save_assessment() would overwrite the flags with the values read before it
    set_potential_duplicate_both_ways_bulk(observation_ids)


def observations_bulk_delete(product: Product, observation_ids: list[int]) -> None:
    observations = _check_observations(product, observation_ids)
    issue_ids: list[str] = []
    for observation in observations:
        issue_ids.append(observation.issue_tracker_issue_id)

    # The pairs are deleted together with the observations
    counterpart_ids = get_counterpart_ids(observation_ids)
    observations.delete()

    check_security_gate(product)
    product.last_observation_change = timezone.now()
    product.save(update_fields=["last_observation_change"])

    set_potential_duplicate_both_ways_bulk(counterpart_ids)


def observations_bulk_mark_duplicates(
    product: Product,
    observation_id: int,
    potential_duplicate_ids: list[int],
) -> None:
    try:
        observation = Observation.objects.get(pk=observation_id)
        if observation.product != product:
            raise ValidationError(f"Observation {observation.pk} does not belong to product {product.pk}")
    except Observation.DoesNotExist:
        raise ValidationError("Observation does not exist")  # pylint: disable=raise-missing-from
        # The DoesNotExist exception itself is not relevant and must not be re-raised

    potential_duplicates = Potential_Duplicate.objects.filter(observation=observation, id__in=potential_duplicate_ids)
    if len(potential_duplicates) != len(potential_duplicate_ids):
        raise ValidationError("Some potential duplicates do not exist")

    observation_ids = [
        potential_duplicate.potential_duplicate_observation_id for potential_duplicate in potential_duplicates
    ]
    duplicates = _check_observations(product, observation_ids)

    duplicate_type = potential_duplicates[0].type
    if duplicate_type == Potential_Duplicate.POTENTIAL_DUPLICATE_TYPE_COMPONENT:
        comment = f"Duplicate of {observation.origin_component_name_version}"
    elif duplicate_type == Potential_Duplicate.POTENTIAL_DUPLICATE_TYPE_SOURCE:
        comment = f"Duplicate of {observation.title} from scanner {observation.scanner}"
    else:
        raise ValidationError("Invalid potential duplicate type")

    rule_engine = Rule_Engine(product)

    for duplicate in duplicates:
        save_assessment(
            observation=duplicate,
            new_severity=None,
            new_status=Status.STATUS_DUPLICATE,
            new_priority=None,
            new_priority_changed=False,
            comment=comment,
            new_vex_justification="",
            new_vex_remediations=None,
            new_risk_acceptance_expiry_date=None,
            propagated_from=None,
            rule_engine=rule_engine,
            defer_security_gate=True,
        )

    check_security_gate(product)

    # After the loop, because save_assessment() would overwrite the flags with the values read before it
    set_potential_duplicate_both_ways_bulk([observation.pk, *observation_ids])


def _check_observations(product: Optional[Product], observation_ids: list[int]) -> QuerySet[Observation]:
    observations = Observation.objects.filter(id__in=observation_ids)
    if len(observations) != len(observation_ids):
        raise ValidationError("Some observations do not exist")

    for observation in observations:
        if product:
            if observation.product != product:
                raise ValidationError(f"Observation {observation.pk} does not belong to product {product.pk}")
        else:
            if not user_has_permission(observation, Permissions.Observation_Assessment):
                raise ValidationError(f"First observation without assessment permission: {observation}")

        current_observation_log = get_current_observation_log(observation)
        if (
            current_observation_log
            and current_observation_log.assessment_status == Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL
        ):
            raise ValidationError("Cannot create new assessment while last assessment still needs approval")

    return observations


def observation_logs_bulk_approval(  # pylint: disable=too-many-positional-arguments
    assessment_status: str,
    rejection_remark: str,
    observation_log_comment: Optional[str],
    observation_log_vex_justification: Optional[str],
    observation_log_vex_remediations: Optional[list[dict]],
    observation_log_ids: list[int],
) -> None:
    observation_logs = _check_observation_logs(None, observation_log_ids)
    for observation_log in observation_logs:
        assessment_approval(
            observation_log,
            assessment_status,
            rejection_remark,
            observation_log_comment,
            observation_log_vex_justification,
            observation_log_vex_remediations,
            defer_security_gate=True,
        )

    check_security_gates(
        Product.objects.filter(pk__in={observation_log.observation.product_id for observation_log in observation_logs})
    )

    set_potential_duplicate_both_ways_bulk([observation_log.observation_id for observation_log in observation_logs])


def _check_observation_logs(product: Optional[Product], observation_log_ids: list[int]) -> QuerySet[Observation_Log]:
    # All logs are locked before the first approval, otherwise a concurrent decision could pass the checks as well
    observation_logs = Observation_Log.objects.select_for_update().filter(id__in=observation_log_ids)
    if len(observation_logs) != len(observation_log_ids):
        raise ValidationError("Some observation logs do not exist")

    for observation_log in observation_logs:
        if product:
            if observation_log.observation.product != product:
                raise ValidationError(f"Observation log {observation_log.pk} does not belong to product {product.pk}")
        else:
            if not user_has_permission(observation_log, Permissions.Observation_Log_Approval):
                raise ValidationError(f"First observation log without approval permission: {observation_log.pk}")
            if observation_log.assessment_status != Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL:
                raise ValidationError(f"First observation log that does not need approval: {observation_log.pk}")
            if get_current_user() == observation_log.user:
                raise ValidationError(
                    f"First observation log where user cannot approve their own assessment: {observation_log.pk}"
                )
            if not user_is_allowed_assessment_approver(observation_log.observation.product):
                raise ValidationError(
                    f"First observation log where user is not an allowed approver: {observation_log.pk}"
                )

    return observation_logs
