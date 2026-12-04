import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, call, patch

from django.db import connection, transaction
from django.db.models import Q
from django.test.utils import CaptureQueriesContext

from application.core.models import Branch, Observation, Observation_Log, Product
from application.core.types import Severity, Status
from application.import_observations.models import Parser
from application.rules.models import Rule
from application.rules.services.evaluator import (
    EvaluationResult,
    _get_affected_observation_pks,
    _load_observations_for_update,
    apply_all_rules_for_product,
    apply_rules_to_enriched_observations,
    evaluate_general_rule,
    general_rule_evaluation_requested,
    request_general_rule_evaluation,
)
from application.rules.services.rule_engine import Rule_Engine
from application.rules.types import Rule_Status, Rule_Type
from unittests.base_test_case import BaseTestCase
from unittests.core.observation_fixtures import ObservationFixtureMixin


class TestGetAffectedObservationPks(unittest.TestCase):
    def setUp(self):
        self.parser = Parser(id=1, name="parser")
        self.rule = Rule(id=1, name="rule", type=Rule_Type.RULE_TYPE_FIELDS)

    @patch("application.rules.services.evaluator.Observation.objects")
    def test_scope_and_linked_observations(self, mock_objects):
        mock_objects.filter.return_value.order_by.return_value.values_list.return_value = [1, 2, 3]

        pks = _get_affected_observation_pks(self.rule)

        self.assertEqual(pks, [1, 2, 3])
        expected_query = Q(product__apply_general_rules=True) | (
            Q(general_rule=self.rule) | Q(general_rule_rego=self.rule)
        )
        mock_objects.filter.assert_called_once_with(expected_query)
        mock_objects.filter.return_value.order_by.assert_called_once_with("pk")
        mock_objects.filter.return_value.order_by.return_value.values_list.assert_called_once_with("pk", flat=True)

    @patch("application.rules.services.evaluator.Observation.objects")
    def test_parser_and_scanner_prefix_narrow_only_the_scope(self, mock_objects):
        """Linked observations outside the parser/scanner scope must still be reverted."""
        mock_objects.filter.return_value.order_by.return_value.values_list.return_value = []
        self.rule.parser = self.parser
        self.rule.scanner_prefix = "scanner_prefix"

        _get_affected_observation_pks(self.rule)

        expected_query = (
            Q(product__apply_general_rules=True) & Q(parser=self.parser) & Q(scanner__startswith="scanner_prefix")
        ) | (Q(general_rule=self.rule) | Q(general_rule_rego=self.rule))
        mock_objects.filter.assert_called_once_with(expected_query)


class TestEvaluateGeneralRule(unittest.TestCase):
    def setUp(self):
        self.product = Product(id=1, name="product", apply_general_rules=True)
        self.rule = Rule(id=1, name="rule", type=Rule_Type.RULE_TYPE_FIELDS)

        self.mock_get_pks = self._patch("application.rules.services.evaluator._get_affected_observation_pks")
        self.mock_load = self._patch("application.rules.services.evaluator._load_observations_for_update")
        self.mock_rule_engine = self._patch("application.rules.services.evaluator.Rule_Engine")
        self.mock_apply_rules = self.mock_rule_engine.return_value.apply_rules_for_observation
        self.mock_check_security_gate = self._patch("application.rules.services.evaluator.check_security_gate")

    def _patch(self, target: str) -> MagicMock:
        patcher = patch(target)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def _observations(self, number: int, product: Product = None) -> list[Observation]:
        product = product if product else self.product
        return [
            Observation(title=f"observation_{number_observation}", product=product)
            for number_observation in range(number)
        ]

    def _mock_observations(self, *observations: Observation) -> None:
        self.mock_load.side_effect = lambda pks: [observations[pk] for pk in pks]
        self.mock_get_pks.return_value = list(range(len(observations)))

    # --- results and rule engine calls ---

    def test_no_affected_observations(self):
        self.mock_get_pks.return_value = []

        result = evaluate_general_rule(self.rule)

        self.assertEqual(result, EvaluationResult(observations_processed=0, observations_changed=0))
        self.mock_load.assert_not_called()
        self.mock_rule_engine.assert_not_called()
        self.mock_check_security_gate.assert_not_called()

    def test_full_rule_engine_pass_for_every_observation(self):
        observations = self._observations(3)
        self._mock_observations(*observations)

        result = evaluate_general_rule(self.rule)

        self.assertEqual(result.observations_processed, 3)
        self.mock_apply_rules.assert_has_calls([call(observation) for observation in observations])

    def test_rule_engine_is_reused_per_product(self):
        product_2 = Product(id=2, name="product_2", apply_general_rules=True)
        observations = self._observations(2) + self._observations(2, product_2) + self._observations(1)
        self._mock_observations(*observations)

        evaluate_general_rule(self.rule)

        self.assertEqual(self.mock_rule_engine.call_count, 2)
        self.mock_rule_engine.assert_has_calls([call(self.product), call(product_2)], any_order=True)

    # --- change detection and security gate ---

    def test_no_changes(self):
        self._mock_observations(*self._observations(3))

        result = evaluate_general_rule(self.rule)

        self.assertEqual(result, EvaluationResult(observations_processed=3, observations_changed=0))
        self.mock_check_security_gate.assert_not_called()

    def test_changed_observations_are_counted(self):
        observations = self._observations(3)
        self._mock_observations(*observations)

        def apply_rules(observation: Observation) -> None:
            if observation is not observations[1]:
                observation.rule_severity = "Critical"
                observation.current_severity = "Critical"

        self.mock_apply_rules.side_effect = apply_rules

        result = evaluate_general_rule(self.rule)

        self.assertEqual(result, EvaluationResult(observations_processed=3, observations_changed=2))

    def test_security_gate_is_checked_once_per_product_with_changes(self):
        product_2 = Product(id=2, name="product_2", apply_general_rules=True)
        observations = self._observations(2) + self._observations(1, product_2)
        self._mock_observations(*observations)

        def apply_rules(observation: Observation) -> None:
            if observation.product == self.product:
                observation.rule_status = "False positive"

        self.mock_apply_rules.side_effect = apply_rules

        evaluate_general_rule(self.rule)

        self.mock_check_security_gate.assert_called_once_with(self.product)

    # --- loading and chunking ---

    @patch("application.rules.services.evaluator.LOCK_CHUNK_SIZE", 2)
    def test_observations_are_loaded_in_chunks_right_before_their_rules_are_applied(self):
        self._mock_observations(*self._observations(3))

        result = evaluate_general_rule(self.rule)

        self.assertEqual(result.observations_processed, 3)
        self.mock_load.assert_has_calls([call((0, 1)), call((2,))])

    def test_deleted_observation_is_skipped(self):
        observation_1 = self._observations(1)[0]
        self.mock_load.side_effect = lambda pks: [observation_1]
        self.mock_get_pks.return_value = [0, 1]

        result = evaluate_general_rule(self.rule)

        self.assertEqual(result.observations_processed, 1)


class TestApplyRulesToEnrichedObservations(ObservationFixtureMixin, BaseTestCase):
    def setUp(self):
        super().setUp()
        self.product_1.apply_general_rules = True
        self.product_1.save()
        # Observation logs written without a request belong to the first superuser
        self.user_admin.save()
        self.rule = Rule.objects.create(
            name="epss",
            product=None,
            type=Rule_Type.RULE_TYPE_REGO,
            enabled=True,
            approval_status=Rule_Status.RULE_STATUS_AUTO_APPROVED,
            rego_module="package rule\n\npriority := 1 if input.epss_score >= 10\n",
        )

    def _hot_observation(self, title: str, **kwargs) -> Observation:
        observation = self._observation(title, **kwargs)
        observation.epss_score = Decimal("12.5")
        observation.save()
        return observation

    def test_apply_rules_to_enriched_observations_sets_priority(self):
        observation = self._hot_observation("hot")

        result = apply_rules_to_enriched_observations([observation.pk])

        observation.refresh_from_db()
        self.assertEqual((result.observations_processed, result.observations_changed), (1, 1))
        self.assertEqual(observation.current_priority, 1)

    def _assert_priority_set_without_general_rules(self, rule_product: Product) -> None:
        self.product_1.apply_general_rules = False
        self.product_1.save()
        self.rule.product = rule_product
        self.rule.save()
        observation = self._hot_observation("hot")

        result = apply_rules_to_enriched_observations([observation.pk])

        observation.refresh_from_db()
        self.assertEqual((result.observations_processed, result.observations_changed), (1, 1))
        self.assertEqual(observation.current_priority, 1)

    def test_apply_rules_to_enriched_observations_with_product_rule(self):
        self._assert_priority_set_without_general_rules(self.product_1)

    def test_apply_rules_to_enriched_observations_with_product_group_rule(self):
        product_group = Product.objects.create(name="product_group", is_product_group=True)
        self.product_1.product_group = product_group

        self._assert_priority_set_without_general_rules(product_group)

    def test_apply_rules_to_enriched_observations_skips_other_branches(self):
        feature = Branch.objects.create(product=self.product_1, name="feature")
        observation = self._hot_observation("hot on feature", branch=feature)

        result = apply_rules_to_enriched_observations([observation.pk])

        observation.refresh_from_db()
        self.assertEqual(result, EvaluationResult(observations_processed=0, observations_changed=0))
        self.assertIsNone(observation.current_priority)

    def test_apply_rules_to_enriched_observations_skips_inactive_and_products_without_rego(self):
        product_2 = Product.objects.create(name="product_2", apply_general_rules=False)
        branch_2 = Branch.objects.create(product=product_2, name="main")
        resolved = self._hot_observation("resolved", status=Status.STATUS_RESOLVED)
        without_rego = self._hot_observation("without rego", product=product_2, branch=branch_2)

        result = apply_rules_to_enriched_observations([resolved.pk, without_rego.pk])

        self.assertEqual(result, EvaluationResult(observations_processed=0, observations_changed=0))

    @patch("application.rules.services.evaluator.Rule_Engine")
    def test_apply_rules_to_enriched_observations_without_rego_rule_does_nothing(self, mock_rule_engine):
        observation = self._hot_observation("hot")
        self.rule.delete()

        # Only the query for the Rego rules, no observations
        with self.assertNumQueries(1):
            result = apply_rules_to_enriched_observations([observation.pk])

        self.assertEqual(result, EvaluationResult(observations_processed=0, observations_changed=0))
        mock_rule_engine.assert_not_called()

    def test_apply_rules_to_enriched_observations_selects_one_nth_of_pks(self):
        observations = [self._hot_observation(f"hot {i}") for i in range(9)]
        now = datetime(2026, 3, 10, 12, tzinfo=UTC)
        expected = sum(1 for observation in observations if observation.pk % 7 == now.date().toordinal() % 7)

        with patch("application.rules.services.evaluator.timezone.now", return_value=now):
            result = apply_rules_to_enriched_observations([], refresh_cycle_days=7)

        self.assertEqual(result.observations_processed, expected)
        self.assertEqual(result.observations_refresh_cycle, expected)
        self.assertEqual(result.observations_changed_data, 0)

    def test_apply_rules_to_enriched_observations_refreshes_all_with_cycle_one(self):
        in_cycle = self._hot_observation("hot in cycle")
        feature_branch = Branch.objects.create(product=self.product_1, name="feature")
        out_of_scope = self._hot_observation("hot on feature", branch=feature_branch)
        resolved = self._hot_observation("resolved", status=Status.STATUS_RESOLVED)

        result = apply_rules_to_enriched_observations([], refresh_cycle_days=1)

        # With N=1 every pk is in the cycle, only the active observation on the default branch is in scope
        self.assertEqual(result.observations_processed, 1)
        self.assertEqual(result.observations_refresh_cycle, 1)
        self.assertEqual(result.observations_changed, 1)
        in_cycle.refresh_from_db()
        self.assertEqual(in_cycle.current_priority, 1)

    def test_apply_rules_to_enriched_observations_counts_overlap_as_changed_data(self):
        observation = self._hot_observation("overlap")

        result = apply_rules_to_enriched_observations([observation.pk], refresh_cycle_days=1)

        # In both sets: processed once and counted as changed data
        self.assertEqual(result.observations_processed, 1)
        self.assertEqual(result.observations_changed_data, 1)
        self.assertEqual(result.observations_refresh_cycle, 0)

    def _assert_each_observation_refreshed_once(self, refresh_cycle_days: int, start: datetime) -> None:
        pks = [self._observation(f"observation {i}").pk for i in range(refresh_cycle_days)]
        selected: list[int] = []
        for day in range(refresh_cycle_days):
            with (
                patch("application.rules.services.evaluator.timezone.now", return_value=start + timedelta(days=day)),
                patch(
                    "application.rules.services.evaluator._apply_rules", return_value=EvaluationResult(0, 0)
                ) as mock_apply_rules,
            ):
                apply_rules_to_enriched_observations([], refresh_cycle_days)
            selected += mock_apply_rules.call_args.args[0]

        self.assertEqual(sorted(selected), pks)

    def test_refresh_cycle_selects_every_observation_once_across_a_month_end(self):
        self._assert_each_observation_refreshed_once(7, datetime(2026, 1, 28, 12, tzinfo=UTC))

    def test_refresh_cycle_longer_than_a_month_selects_every_observation_once(self):
        self._assert_each_observation_refreshed_once(40, datetime(2026, 2, 10, 12, tzinfo=UTC))

    def test_apply_rules_to_enriched_observations_without_rego_rules(self):
        observation = self._hot_observation("hot")
        self.rule.enabled = False
        self.rule.save()

        result = apply_rules_to_enriched_observations([observation.pk], refresh_cycle_days=1)

        self.assertEqual(
            result,
            EvaluationResult(observations_processed=0, observations_changed=0),
        )


class TestRuleEvaluationKeepsConcurrentChanges(ObservationFixtureMixin, BaseTestCase):
    """Issue #5189: changes another request commits while the rule pass runs must not be overwritten."""

    # staticmethod: a plain class attribute would bind the test case instance on self.APPLY(...)
    APPLY = staticmethod(Rule_Engine.apply_rules_for_observation)

    def setUp(self):
        super().setUp()
        self.product_1.apply_general_rules = True
        self.product_1.save()
        # Observation logs written without a request belong to the first superuser
        self.user_admin.save()
        self.rule = Rule.objects.create(
            name="epss",
            product=None,
            type=Rule_Type.RULE_TYPE_REGO,
            enabled=True,
            approval_status=Rule_Status.RULE_STATUS_AUTO_APPROVED,
            rego_module='package rule\n\nstatus := "Not affected" if input.epss_score >= 10\n',
        )

    def _hot_observation(self, title: str) -> Observation:
        observation = self._observation(title)
        observation.epss_score = Decimal("12.5")
        observation.save()
        return observation

    def _change_then_apply(self, target: Observation, **changes):
        # Reproduction mechanism of issue #5189: commit a concurrent change, then apply the
        # real rules. Targets the LATER observation, with one observation per lock chunk: the
        # change lands after the pks are collected (red before the fix) but before the chunk of
        # the target is locked and loaded (green after the fix). Inside a chunk the row locks keep
        # concurrent writers out, which SQLite cannot show.
        def change_then_apply(rule_engine, observation):
            Observation.objects.filter(pk=target.pk).update(**changes)
            self.APPLY(rule_engine, observation)

        return change_then_apply

    @patch("application.rules.services.evaluator.LOCK_CHUNK_SIZE", 1)
    def test_evaluate_does_not_overwrite_import_result(self):
        first = self._hot_observation("first")
        second = self._hot_observation("second")

        with patch.object(
            Rule_Engine,
            "apply_rules_for_observation",
            autospec=True,
            side_effect=self._change_then_apply(
                second,
                parser_status=Status.STATUS_RESOLVED,
                current_status=Status.STATUS_RESOLVED,
            ),
        ):
            evaluate_general_rule(self.rule)

        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(Status.STATUS_NOT_AFFECTED, first.current_status)
        self.assertEqual(Status.STATUS_RESOLVED, second.parser_status)
        self.assertEqual(Status.STATUS_RESOLVED, second.current_status)

    @patch("application.rules.services.evaluator.LOCK_CHUNK_SIZE", 1)
    def test_evaluate_does_not_overwrite_assessment_severity(self):
        self._hot_observation("first")  # processed before the target observation
        second = self._hot_observation("second")
        self.rule.rego_module = 'package rule\n\nseverity := "Low" if input.epss_score >= 10\n'
        self.rule.save()

        with patch.object(
            Rule_Engine,
            "apply_rules_for_observation",
            autospec=True,
            side_effect=self._change_then_apply(
                second,
                assessment_severity=Severity.SEVERITY_MEDIUM,
                current_severity=Severity.SEVERITY_MEDIUM,
            ),
        ):
            evaluate_general_rule(self.rule)

        second.refresh_from_db()
        self.assertEqual(Severity.SEVERITY_MEDIUM, second.current_severity)

    def test_evaluate_defers_product_observation_change_to_the_end_of_the_chunk(self):
        self._hot_observation("first")
        self._hot_observation("second")
        product = Product.objects.get(pk=self.product_1.pk)

        # Inside an outer transaction, as in a request, the locks last until its end and the chunks add no savepoints
        with transaction.atomic(), CaptureQueriesContext(connection) as context:
            evaluate_general_rule(self.rule)

        self.assertFalse([query for query in context.captured_queries if query["sql"].startswith("SAVEPOINT")])

        # Observations left by other test modules may belong to other products, only this product counts
        product_updates = [
            query["sql"]
            for query in context.captured_queries
            if query["sql"].startswith('UPDATE "core_product" SET "last_observation_change" = ')
            and query["sql"].endswith(f'WHERE "core_product"."id" = {self.product_1.pk}')
        ]
        self.assertEqual(1, len(product_updates))
        product.refresh_from_db()
        latest_log = Observation_Log.objects.filter(observation__product=self.product_1).latest("created")
        self.assertEqual(latest_log.created, product.last_observation_change)

    @patch("application.rules.services.evaluator.transaction.get_autocommit", return_value=True)
    def test_evaluate_writes_product_observation_change_after_each_chunk_transaction(self, _mock):
        self._hot_observation("first")
        self._hot_observation("second")

        # Without an outer transaction, as in a background task, the chunks' atomic blocks are savepoints here
        with CaptureQueriesContext(connection) as context:
            evaluate_general_rule(self.rule)

        depth = 0
        depths_of_product_updates = []
        for query in context.captured_queries:
            sql = query["sql"]
            if sql.startswith("SAVEPOINT"):
                depth += 1
            elif sql.startswith(("RELEASE SAVEPOINT", "ROLLBACK TO SAVEPOINT")):
                depth -= 1
            # Observations left by other test modules may belong to other products, only this product counts
            elif sql.startswith('UPDATE "core_product" SET "last_observation_change" = ') and sql.endswith(
                f'WHERE "core_product"."id" = {self.product_1.pk}'
            ):
                depths_of_product_updates.append(depth)
        # One write for the chunk, none while its rows are locked
        self.assertEqual([0], depths_of_product_updates)

    def test_load_observations_for_update_reads_related_objects_in_one_query(self):
        second = self._hot_observation("second")
        first = self._hot_observation("first")

        with transaction.atomic(), CaptureQueriesContext(connection) as context:
            loaded = _load_observations_for_update([first.pk, second.pk])
            _ = [(o.product.product_group, o.branch, o.parser, o.origin_service) for o in loaded]

        # One query takes the row locks in pk order and reads the related objects
        self.assertEqual(1, len(context.captured_queries))
        self.assertEqual([second.pk, first.pk], [o.pk for o in loaded])

    @patch("application.rules.services.evaluator.LOCK_CHUNK_SIZE", 1)
    def test_apply_all_rules_does_not_overwrite_import_result(self):
        first = self._hot_observation("first")
        second = self._hot_observation("second")

        with patch.object(
            Rule_Engine,
            "apply_rules_for_observation",
            autospec=True,
            side_effect=self._change_then_apply(
                second,
                parser_status=Status.STATUS_RESOLVED,
                current_status=Status.STATUS_RESOLVED,
            ),
        ):
            apply_all_rules_for_product(self.product_1)

        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(Status.STATUS_NOT_AFFECTED, first.current_status)
        self.assertEqual(Status.STATUS_RESOLVED, second.current_status)

    def test_apply_all_rules_for_product_group(self):
        product_group = Product.objects.create(name="product_group", is_product_group=True)
        self.product_1.product_group = product_group
        self.product_1.save()
        self.rule.product = product_group  # the rule of the group applies to the member product
        self.rule.save()
        member_rule = Rule.objects.create(  # the member's own rule must survive
            name="member_rule",
            product=self.product_1,
            type=Rule_Type.RULE_TYPE_FIELDS,
            title="member",
            new_severity=Severity.SEVERITY_LOW,
            enabled=True,
            approval_status=Rule_Status.RULE_STATUS_AUTO_APPROVED,
        )
        observation = self._hot_observation("member")

        apply_all_rules_for_product(product_group)

        observation.refresh_from_db()
        self.assertEqual(Status.STATUS_NOT_AFFECTED, observation.current_status)
        self.assertEqual(member_rule, observation.product_rule)
        self.assertEqual(Severity.SEVERITY_LOW, observation.current_severity)

    @patch("application.rules.services.evaluator.check_security_gate")
    @patch("application.rules.services.evaluator.Product.objects")
    def test_apply_all_rules_locks_the_products_first_when_not_autocommit(
        self, mock_product_objects, mock_check_security_gate
    ):
        """Inside the request transaction the products have to be locked before any observation,
        in pk order, to avoid an AB-BA deadlock with imports (which lock the product first)."""
        lock_query = mock_product_objects.filter.return_value
        self._hot_observation("hot")

        with patch("application.rules.services.evaluator.transaction.get_autocommit", return_value=False):
            apply_all_rules_for_product(self.product_1)

        mock_product_objects.filter.assert_called_once_with(pk=self.product_1.pk)
        lock_query.select_for_update.assert_called_once()
        lock_query.select_for_update.return_value.only.assert_called_once_with("pk")


class TestRequestGeneralRuleEvaluation(unittest.TestCase):
    def test_signal_is_sent_with_the_rule_id(self):
        received = []

        def dummy_receiver(sender, rule_id, **kwargs):  # pylint: disable=unused-argument
            received.append((sender, rule_id))

        general_rule_evaluation_requested.connect(dummy_receiver)
        self.addCleanup(general_rule_evaluation_requested.disconnect, dummy_receiver)

        request_general_rule_evaluation(1)

        self.assertEqual(received, [(Rule, 1)])
