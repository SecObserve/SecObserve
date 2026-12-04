from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import batched

from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Mod
from django.dispatch import Signal
from django.utils import timezone

from application.core.models import Observation, Product
from application.core.queries.product import get_default_branch_filter
from application.core.services.security_gate import check_security_gate
from application.core.types import Status
from application.rules.models import Rule
from application.rules.services.rule_engine import Rule_Engine
from application.rules.types import Rule_Status, Rule_Type

CHUNK_SIZE = 1000
# Observations locked per transaction: an import waits for at most one chunk of rule work
LOCK_CHUNK_SIZE = 100

# Requests a background evaluation of a general rule. The receiver lives in
# application.background_tasks, which is a higher layer and must not be imported from here.
general_rule_evaluation_requested = Signal()


def request_general_rule_evaluation(rule_id: int) -> None:
    general_rule_evaluation_requested.send(sender=Rule, rule_id=rule_id)


@dataclass
class EvaluationResult:
    observations_processed: int
    observations_changed: int
    observations_changed_data: int = 0
    observations_refresh_cycle: int = 0


def evaluate_general_rule(rule: Rule) -> EvaluationResult:
    """
    Applies a general rule to all observations of products with apply_general_rules
    enabled and reverts stale effects. A disabled or unapproved rule is revert-only.
    """
    return _apply_rules(_get_affected_observation_pks(rule))


def apply_all_rules_for_product(product: Product) -> None:
    """
    Applies the rules of the product (or of each member product of the product group, which
    include the group's rules) to all observations. Runs in the foreground in the request of the
    /api/products/{id}/apply_rules/ endpoint.
    """
    if product.is_product_group:
        query = Observation.objects.filter(product__product_group=product)
        member_products = product.products.order_by("pk")
    else:
        query = Observation.objects.filter(product=product)
        member_products = Product.objects.filter(pk=product.pk)
    observation_pks = list(query.order_by("pk").values_list("pk", flat=True))

    # Inside a request the observation locks last until its end, imports lock the product first
    if not transaction.get_autocommit():
        list(member_products.select_for_update().only("pk"))

    _apply_rule_pass(observation_pks)

    if product.is_product_group:
        for member_product in product.products.all():
            check_security_gate(member_product)
    else:
        check_security_gate(product)


# Default branches only: the product gate reads them, other branches and tags get current data at their next import
def apply_rules_to_enriched_observations(
    observation_pks: Iterable[int], refresh_cycle_days: int = 0
) -> EvaluationResult:
    rego_rules = list(
        Rule.objects.filter(
            type=Rule_Type.RULE_TYPE_REGO,
            enabled=True,
            approval_status__in=[Rule_Status.RULE_STATUS_APPROVED, Rule_Status.RULE_STATUS_AUTO_APPROVED],
        ).values_list("product_id", "product__is_product_group")
    )
    if not rego_rules:
        return EvaluationResult(observations_processed=0, observations_changed=0)

    rule_products = [product for product, is_group in rego_rules if product and not is_group]
    rule_groups = [product for product, is_group in rego_rules if is_group]
    products = Q(product__in=rule_products) | Q(product__product_group__in=rule_groups)
    if any(product is None for product, _ in rego_rules):
        products |= Q(product__apply_general_rules=True)
    observations = Observation.objects.filter(
        products, get_default_branch_filter(), current_status__in=Status.STATUS_ACTIVE
    )

    changed_data_pks: set[int] = set()
    for chunk in batched(observation_pks, CHUNK_SIZE):
        changed_data_pks.update(observations.filter(pk__in=chunk).values_list("pk", flat=True))

    cycle_pks: set[int] = set()
    if refresh_cycle_days > 0:
        # A continuous day number: the day of the month would skip or repeat remainders at every month end
        remainder = timezone.localdate().toordinal() % refresh_cycle_days
        cycle_pks = set(
            observations.alias(pk_mod=Mod("pk", refresh_cycle_days))
            .filter(pk_mod=remainder)
            .values_list("pk", flat=True)
        )

    result = _apply_rules(sorted(changed_data_pks | cycle_pks))
    result.observations_changed_data = len(changed_data_pks)
    result.observations_refresh_cycle = len(cycle_pks - changed_data_pks)
    return result


def _apply_rules(observation_pks: Sequence[int]) -> EvaluationResult:
    result, products_with_changes = _apply_rule_pass(observation_pks)

    for product in products_with_changes.values():
        check_security_gate(product)

    return result


def _get_affected_observation_pks(rule: Rule) -> list[int]:
    # No user-based product filtering: no current user exists in a background task.
    scope = Q(product__apply_general_rules=True)
    if rule.parser:
        scope &= Q(parser=rule.parser)
    if rule.scanner_prefix:
        scope &= Q(scanner__startswith=rule.scanner_prefix)

    # Linked observations are not narrowed by the scope, so stale effects are reverted
    # even after the rule's matchers, its type or a product's flag have been changed.
    linked = Q(general_rule=rule) | Q(general_rule_rego=rule)

    # Ordered, so that runs inside a transaction lock the rows in the same order
    return list(Observation.objects.filter(scope | linked).order_by("pk").values_list("pk", flat=True))


_OBSERVATION_RELATED = (
    "product",
    "product__product_group",
    "branch",
    "origin_service",
    "parser",
    "general_rule",
    "product_rule",
    "general_rule_rego",
    "product_rule_rego",
)


def _load_observations_for_update(pks: Sequence[int]) -> list[Observation]:
    """Load observations with row locks in pk order, must be called inside a transaction."""
    # of=self locks only the observations, PostgreSQL rejects locking the nullable side of an outer join
    return list(
        Observation.objects.select_for_update(of=("self",))
        .select_related(*_OBSERVATION_RELATED)
        .filter(pk__in=pks)
        .order_by("pk")
    )


def _apply_rule_pass(observation_pks: Iterable[int]) -> tuple[EvaluationResult, dict[int, Product]]:
    """Apply the rules to the observations, reloaded with row locks in chunks of LOCK_CHUNK_SIZE.
    The last_observation_change timestamp is written after each chunk's transaction, because an
    import locks the product before the observations."""
    processed = 0
    changed = 0
    products_with_changes: dict[int, Product] = {}
    rule_engines: dict[int, Rule_Engine] = {}
    in_transaction = not transaction.get_autocommit()

    for chunk in batched(observation_pks, LOCK_CHUNK_SIZE):
        products: dict[int, Product] = {}  # one shared Product instance per chunk collects the deferred timestamp
        # Inside a request the locks last until its end anyway, a savepoint per chunk would only add round trips
        with transaction.atomic(savepoint=not in_transaction):
            # Observations deleted after their pks were collected are missing
            for observation in _load_observations_for_update(chunk):
                product = products.setdefault(observation.product_id, observation.product)
                product.defer_observation_change = True
                observation.product = product

                # The engine of a member product includes the rules of its product group
                rule_engine = rule_engines.get(product.pk)
                if not rule_engine:
                    rule_engine = rule_engines[product.pk] = Rule_Engine(product)
                snapshot_before = _snapshot(observation)
                rule_engine.apply_rules_for_observation(observation)

                processed += 1
                if _snapshot(observation) != snapshot_before:
                    changed += 1
                    products_with_changes[product.pk] = product

        _flush_deferred_observation_changes(products)

    return EvaluationResult(observations_processed=processed, observations_changed=changed), products_with_changes


def _flush_deferred_observation_changes(products: dict[int, Product]) -> None:
    # Mirror of the flush at the end of _process_data in import_observations.py
    for product in products.values():
        product.defer_observation_change = False
        # An unsaved product looks dirty in every field to django-dirty-fields, it has nothing to flush
        # pylint: disable-next=protected-access
        if not product._state.adding and "last_observation_change" in product.get_dirty_fields():
            product.save(update_fields=["last_observation_change"])


def _snapshot(observation: Observation) -> tuple:
    """All observation fields the rule engine pass can change, to detect changes."""
    return (
        observation.general_rule_id,
        observation.product_rule_id,
        observation.general_rule_rego_id,
        observation.product_rule_rego_id,
        observation.rule_severity,
        observation.rule_status,
        observation.rule_priority,
        observation.rule_vex_justification,
        observation.rule_vex_remediations,
        observation.rule_rego_severity,
        observation.rule_rego_status,
        observation.rule_rego_priority,
        observation.rule_rego_vex_justification,
        observation.rule_rego_vex_remediations,
        observation.current_severity,
        observation.current_status,
        observation.current_priority,
        observation.current_vex_justification,
        observation.current_vex_remediations,
        observation.risk_acceptance_expiry_date,
    )
