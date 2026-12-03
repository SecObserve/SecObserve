from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from itertools import batched
from typing import Optional

from django.db import transaction
from django.db.models import Q
from django.dispatch import Signal

from application.core.models import Observation, Product
from application.core.queries.product import get_default_branch_filter
from application.core.services.security_gate import check_security_gate
from application.core.types import Status
from application.rules.models import Rule
from application.rules.services.rule_engine import Rule_Engine
from application.rules.types import Rule_Status, Rule_Type

CHUNK_SIZE = 1000

# Requests a background evaluation of a general rule. The receiver lives in
# application.background_tasks, which is a higher layer and must not be imported from here.
general_rule_evaluation_requested = Signal()


def request_general_rule_evaluation(rule_id: int) -> None:
    general_rule_evaluation_requested.send(sender=Rule, rule_id=rule_id)


@dataclass
class EvaluationResult:
    observations_processed: int
    observations_changed: int


def evaluate_general_rule(rule: Rule) -> EvaluationResult:
    """
    Applies a general rule to all observations of products with apply_general_rules
    enabled and reverts stale effects. A disabled or unapproved rule is revert-only.
    """
    return _apply_rules(_get_affected_observation_pks(rule))


def apply_all_rules_for_product(product: Product) -> None:
    """
    Applies the rules of the product (or of the product group to the member products)
    to all observations. Runs in the foreground in the request of the
    /api/products/{id}/apply_rules/ endpoint.
    """
    rule_engine = Rule_Engine(product)
    if product.is_product_group:
        query = Observation.objects.filter(product__product_group=product)
        member_products = product.products.order_by("pk")
    else:
        query = Observation.objects.filter(product=product)
        member_products = Product.objects.filter(pk=product.pk)
    observation_pks = list(query.order_by("pk").values_list("pk", flat=True))

    # The request runs in a transaction (ATOMIC_REQUESTS), so every observation lock
    # of the pass below is held until the request ends and the locks above are only
    # savepoints. Imports lock the product before its observations (see _process_data),
    # so the products have to be locked up front, in pk order, to avoid an AB-BA deadlock.
    if not transaction.get_autocommit():
        list(member_products.select_for_update().only("pk"))

    _apply_rule_pass(observation_pks, lambda observation: rule_engine)

    if product.is_product_group:
        for member_product in product.products.all():
            check_security_gate(member_product)
    else:
        check_security_gate(product)


# Default branches only: the product gate reads them, other branches and tags get current data at their next import
def apply_rules_to_enriched_observations(observation_pks: Iterable[int]) -> EvaluationResult:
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

    pks: list[int] = []
    for chunk in batched(observation_pks, CHUNK_SIZE):
        pks += observations.filter(pk__in=chunk).values_list("pk", flat=True)
    return _apply_rules(pks)


def _apply_rules(observation_pks: Sequence[int]) -> EvaluationResult:
    rule_engines: dict[int, Rule_Engine] = {}

    def engine_for(observation: Observation) -> Rule_Engine:
        rule_engine = rule_engines.get(observation.product.pk)
        if not rule_engine:
            rule_engine = Rule_Engine(observation.product)
            rule_engines[observation.product.pk] = rule_engine
        return rule_engine

    result, products_with_changes = _apply_rule_pass(observation_pks, engine_for)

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

    # Ordered, so that two concurrent evaluation runs lock the rows in the same order.
    return list(Observation.objects.filter(scope | linked).order_by("pk").values_list("pk", flat=True))


def _load_observation_for_update(pk: int) -> Optional[Observation]:
    """Load a single observation with a row lock, must be called inside a transaction."""
    # Join-free locked query: select_for_update() over select_related with
    # nullable FKs raises NotSupportedError on PostgreSQL and takes row locks
    # on joined rows on MySQL (deadlock window with imports). Related objects
    # lazy-load as plain SELECTs inside the transaction, without locking them.
    return Observation.objects.select_for_update().filter(pk=pk).first()


def _apply_rule_pass(
    observation_pks: Iterable[int], engine_for: Callable[[Observation], Rule_Engine]
) -> tuple[EvaluationResult, dict[int, Product]]:
    """Apply the rules to each observation; each observation is reloaded in a short transaction.
    Like an import (see _process_data), the last_observation_change timestamp is deferred to the
    end of the chunk while each observation's change commits right away, but only inside an outer
    transaction - without one, a crash must not leave committed changes without a new timestamp."""
    processed = 0
    changed = 0
    products_with_changes: dict[int, Product] = {}
    defer_observation_change = not transaction.get_autocommit()

    for chunk in batched(observation_pks, CHUNK_SIZE):
        products: dict[int, Product] = {}  # one shared Product instance per chunk
        for pk in chunk:
            with transaction.atomic():
                observation = _load_observation_for_update(pk)
                if observation is None:
                    continue  # the observation was deleted after its pk was collected
                # The shared product instance collects the timestamp, no per-observation save.
                # product_id avoids loading the product of every observation.
                product = products.get(observation.product_id)
                if product is None:
                    product = observation.product
                    products[observation.product_id] = product
                product.defer_observation_change = defer_observation_change
                observation.product = product

                rule_engine = engine_for(observation)
                snapshot_before = _snapshot(observation)
                rule_engine.apply_rules_for_observation(observation)

                processed += 1
                if _snapshot(observation) != snapshot_before:
                    changed += 1
                    products_with_changes[product.pk] = product

        if defer_observation_change:
            _flush_deferred_observation_changes(products)
        else:
            for product in products.values():
                product.defer_observation_change = False

    return EvaluationResult(observations_processed=processed, observations_changed=changed), products_with_changes


def _flush_deferred_observation_changes(products: dict[int, Product]) -> None:
    # Mirror of the flush at the end of _process_data in import_observations.py
    for product in products.values():
        product.defer_observation_change = False
        # Products never loaded from the database have no persisted timestamp to flush,
        # django-dirty-fields would consider such instances dirty in every field.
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
