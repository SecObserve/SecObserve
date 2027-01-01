from datetime import date
from itertools import permutations
from unittest.mock import call, patch

from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from application.access_control.models import User
from application.commons.services import global_request
from application.core.models import (
    Branch,
    Observation,
    Observation_Log,
    Potential_Duplicate,
    Product,
)
from application.core.services.assessment import save_assessment
from application.core.services.observations_bulk_actions import (
    _check_observations,
    observation_logs_bulk_approval,
    observations_bulk_assessment,
    observations_bulk_delete,
    observations_bulk_mark_duplicates,
)
from application.core.services.potential_duplicates import (
    set_potential_duplicate_both_ways,
)
from application.core.services.security_gate import check_security_gates
from application.core.types import (
    Assessment_Status,
    Severity,
    Status,
    VEX_Justification,
)
from application.import_observations.models import Parser
from unittests.base_test_case import BaseTestCase


class TestObservationsBulkActions(BaseTestCase):
    def setUp(self):
        super().setUp()
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)

    @patch("application.core.services.observations_bulk_actions._check_observations")
    @patch("application.core.services.observations_bulk_actions.save_assessment")
    @patch("application.core.services.observations_bulk_actions.Rule_Engine")
    def test_observations_bulk_assessment(self, rule_engine_mock, save_mock, check_mock):
        observation_2 = Observation()
        check_mock.return_value = [self.observation_1, observation_2]

        observations_bulk_assessment(
            product=self.product_1,
            new_severity=Severity.SEVERITY_CRITICAL,
            new_status=Status.STATUS_OPEN,
            new_priority=1,
            new_priority_changed=True,
            comment="comment",
            observation_ids=[1, 2],
            new_vex_justification=VEX_Justification.JUSTIFICATION_COMPONENT_NOT_PRESENT,
            new_vex_remediations="remediation",
            new_risk_acceptance_expiry_date=date(2024, 7, 1),
        )

        check_mock.assert_called_with(self.product_1, [1, 2])
        rule_engine_mock.assert_called_once_with(self.product_1)
        rule_engine = rule_engine_mock.return_value
        expected_calls = [
            call(
                observation=self.observation_1,
                new_severity=Severity.SEVERITY_CRITICAL,
                new_status=Status.STATUS_OPEN,
                new_priority=1,
                new_priority_changed=True,
                comment="comment",
                new_vex_justification=VEX_Justification.JUSTIFICATION_COMPONENT_NOT_PRESENT,
                new_vex_remediations="remediation",
                new_risk_acceptance_expiry_date=date(2024, 7, 1),
                propagated_from=None,
                rule_engine=rule_engine,
                defer_security_gate=True,
            ),
            call(
                observation=observation_2,
                new_severity=Severity.SEVERITY_CRITICAL,
                new_status=Status.STATUS_OPEN,
                new_priority=1,
                new_priority_changed=True,
                comment="comment",
                new_vex_justification=VEX_Justification.JUSTIFICATION_COMPONENT_NOT_PRESENT,
                new_vex_remediations="remediation",
                new_risk_acceptance_expiry_date=date(2024, 7, 1),
                propagated_from=None,
                rule_engine=rule_engine,
                defer_security_gate=True,
            ),
        ]
        save_mock.assert_has_calls(expected_calls, any_order=False)

    @patch("application.core.services.observations_bulk_actions._check_observations")
    @patch("django.db.models.query.QuerySet.delete")
    @patch("application.core.services.observations_bulk_actions.get_current_user")
    @patch("application.core.services.observations_bulk_actions.check_security_gate")
    @patch("application.core.models.Product.save")
    def test_observations_bulk_delete(
        self,
        product_save_mock,
        check_security_gate_mock,
        current_user_mock,
        delete_mock,
        check_mock,
    ):
        observations = Observation.objects.all()
        for observation in observations:
            observation.issue_tracker_issue_id = f"issue_{observation.pk}"
        check_mock.return_value = observations
        current_user_mock.return_value = self.user_internal

        observations_bulk_delete(self.product_1, [1, 2])

        check_mock.assert_called_with(self.product_1, [1, 2])
        delete_mock.assert_called_once()
        calls = [
            call(self.product_1, "issue_1", self.user_internal),
            call(self.product_1, "issue_2", self.user_internal),
        ]
        check_security_gate_mock.assert_called_once()
        self.product_1.save.assert_called_once_with(update_fields=["last_observation_change"])

    @patch("application.core.models.Observation.objects.filter")
    def test_check_observations_count(self, mock):
        mock.return_value.count.return_value = 1

        with self.assertRaises(ValidationError) as e:
            _check_observations(self.product_1, [1, 2])

        self.assertEqual(
            str(e.exception),
            "[ErrorDetail(string='Some observations do not exist', code='invalid')]",
        )

    def test_check_observation_not_in_product(self):
        product_2 = Product.objects.get(pk=2)

        with self.assertRaises(ValidationError) as e:
            _check_observations(product_2, [1])

        self.assertEqual(
            str(e.exception),
            "[ErrorDetail(string='Observation 1 does not belong to product 2', code='invalid')]",
        )

    def test_check_observation_product_success(self):
        product_1 = Product.objects.get(pk=1)

        observations = _check_observations(product_1, [1])

        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0], Observation.objects.get(pk=1))

    @patch("application.core.services.observations_bulk_actions.user_has_permission")
    def test_check_observation_no_product_no_permission(self, mock_user_has_permission):
        mock_user_has_permission.return_value = False

        with self.assertRaises(ValidationError) as e:
            _check_observations(None, [1])

        self.assertEqual(
            str(e.exception),
            "[ErrorDetail(string='First observation without assessment permission: db_product_internal / db_observation_internal', code='invalid')]",
        )

    @patch("application.core.services.observations_bulk_actions.user_has_permission")
    def test_check_observation_no_product_success(self, mock_user_has_permission):
        mock_user_has_permission.return_value = True

        observations = _check_observations(None, [1])

        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0], Observation.objects.get(pk=1))


class TestObservationsBulkActionsPotentialDuplicates(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.parser = Parser.objects.create(name="parser_for_bulk_assessment", type="SCA", source="File")
        self.product = Product.objects.create(name="product_for_bulk_assessment")

        # User of the observation logs, as there is no request
        self.user = User.objects.create(username="bulk_assessment@example.com", is_superuser=True)

    def _create_group(self, size, product=None, assessment_status="", has_potential_duplicates=True, branch=None):
        """Observations that are all potential duplicates of each other"""
        observations = [
            Observation.objects.create(
                product=product or self.product,
                branch=branch,
                parser=self.parser,
                title="CVE-1",
                origin_component_name=f"component_{number}",
                parser_status=Status.STATUS_OPEN,
                assessment_status=assessment_status,
                has_potential_duplicates=has_potential_duplicates,
                import_last_seen=timezone.now(),
            )
            for number in range(size)
        ]
        Potential_Duplicate.objects.bulk_create(
            Potential_Duplicate(
                observation=observation,
                potential_duplicate_observation=potential_duplicate_observation,
                type=Potential_Duplicate.POTENTIAL_DUPLICATE_TYPE_COMPONENT,
            )
            for observation, potential_duplicate_observation in permutations(observations, 2)
        )
        return observations

    def _assess(self, observations, new_status, product=None):
        observations_bulk_assessment(
            product=product,
            new_severity=None,
            new_status=new_status,
            new_priority=None,
            new_priority_changed=False,
            comment="comment",
            observation_ids=[observation.pk for observation in observations],
            new_vex_justification="",
            new_vex_remediations=None,
            new_risk_acceptance_expiry_date=None,
        )

    def _assert_observations(self, observations, status, has_potential_duplicates):
        for observation in observations:
            observation.refresh_from_db()
            self.assertEqual(status, observation.current_status)
            self.assertEqual(has_potential_duplicates, observation.has_potential_duplicates)

    def test_counterpart_loses_flag(self):
        assessed, counterpart = self._create_group(2)

        self._assess([assessed], Status.STATUS_FALSE_POSITIVE, self.product)

        self._assert_observations([assessed], Status.STATUS_FALSE_POSITIVE, False)
        self._assert_observations([counterpart], Status.STATUS_OPEN, False)

    def test_counterparts_with_another_active_counterpart_keep_flag(self):
        assessed, *counterparts = self._create_group(3)

        self._assess([assessed], Status.STATUS_FALSE_POSITIVE, self.product)

        self._assert_observations([assessed], Status.STATUS_FALSE_POSITIVE, False)
        self._assert_observations(counterparts, Status.STATUS_OPEN, True)

    def test_whole_group_loses_flag(self):
        observations = self._create_group(3)

        self._assess(observations, Status.STATUS_FALSE_POSITIVE, self.product)

        self._assert_observations(observations, Status.STATUS_FALSE_POSITIVE, False)

    def test_reopening_sets_flag(self):
        *reopened, counterpart = self._create_group(
            3, assessment_status=Status.STATUS_FALSE_POSITIVE, has_potential_duplicates=False
        )
        counterpart.assessment_status = ""
        counterpart.save()
        self.product.refresh_from_db()
        self.assertFalse(self.product.has_potential_duplicates)

        self._assess(reopened, Status.STATUS_OPEN, self.product)

        self._assert_observations([*reopened, counterpart], Status.STATUS_OPEN, True)
        self.product.refresh_from_db()
        self.assertTrue(self.product.has_potential_duplicates)

    @patch("application.authorization.services.authorization.get_current_user")
    def test_several_products(self, current_user_mock):
        current_user_mock.return_value = self.user
        product_2 = Product.objects.create(name="product_2_for_bulk_assessment")
        closed, former_duplicate = self._create_group(2)
        closed_2, *still_duplicates = self._create_group(3, product=product_2)

        self._assess([closed, closed_2], Status.STATUS_FALSE_POSITIVE)

        self._assert_observations([closed, closed_2], Status.STATUS_FALSE_POSITIVE, False)
        self._assert_observations([former_duplicate], Status.STATUS_OPEN, False)
        self._assert_observations(still_duplicates, Status.STATUS_OPEN, True)

    @patch("application.core.services.security_gate.send_product_security_gate_notification")
    @patch("application.authorization.services.authorization.get_current_user")
    def test_security_gate_is_checked_once_per_product(self, current_user_mock, notification_mock):
        current_user_mock.return_value = self.user
        product_2 = Product.objects.create(name="product_2_for_bulk_assessment")
        products = [self.product, product_2]
        observations = []
        for product in products:
            product.security_gate_active = True
            product.security_gate_threshold_unknown = 0
            product.propagate_branches = [{"propagate_to": "b.*"}]
            product.save()
            default_branch = Branch.objects.create(product=product, name="b1", is_default_branch=True)
            other_branch = Branch.objects.create(product=product, name="b2")
            # Only the propagated assessments change the observations of the default branch
            self._create_group(2, product=product, branch=default_branch)
            observations += self._create_group(2, product=product, branch=other_branch)
        check_security_gates(Product.objects.filter(pk__in=[product.pk for product in products]))
        for product in products:
            product.refresh_from_db()
            self.assertFalse(product.security_gate_passed)
        notification_mock.reset_mock()

        with patch("application.core.services.assessment.check_security_gate") as check_mock:
            self._assess(observations, Status.STATUS_FALSE_POSITIVE)

        check_mock.assert_not_called()
        self.assertEqual(2, notification_mock.call_count)
        for product in products:
            product.refresh_from_db()
            self.assertTrue(product.security_gate_passed)

    def test_approval_required_keeps_flags(self):
        self.product.assessments_need_approval = True
        self.product.save()
        assessed, counterpart = self._create_group(2)

        self._assess([assessed], Status.STATUS_FALSE_POSITIVE, self.product)

        self._assert_observations([assessed, counterpart], Status.STATUS_OPEN, True)

    def test_number_of_queries_is_independent_of_the_number_of_pairs(self):
        # The first assessment of a product needs additional queries
        self._assess(self._create_group(1), Status.STATUS_FALSE_POSITIVE, self.product)

        number_of_queries = []
        for size in (3, 30):
            assessed, *counterparts = self._create_group(size)

            with CaptureQueriesContext(connection) as queries:
                self._assess([assessed], Status.STATUS_FALSE_POSITIVE, self.product)

            self._assert_observations(counterparts, Status.STATUS_OPEN, True)
            number_of_queries.append(len(queries))

        self.assertEqual(number_of_queries[0], number_of_queries[1])

    def _create_groups_on_two_branches(self):
        self.product.propagate_branches = [{"propagate_to": "b.*"}]
        self.product.save()
        return [
            self._create_group(2, branch=Branch.objects.create(product=self.product, name=name))
            for name in ("b1", "b2")
        ]

    def _assert_propagated_and_not_flagged(self, groups):
        for closed, counterpart in groups:
            self._assert_observations([closed], Status.STATUS_FALSE_POSITIVE, False)
            self._assert_observations([counterpart], Status.STATUS_OPEN, False)

    def test_propagated_bulk_assessment(self):
        groups = self._create_groups_on_two_branches()

        self._assess([groups[0][0]], Status.STATUS_FALSE_POSITIVE, self.product)

        self._assert_propagated_and_not_flagged(groups)

    def test_propagated_single_assessment(self):
        groups = self._create_groups_on_two_branches()
        assessed = groups[0][0]

        save_assessment(
            observation=assessed,
            new_severity=None,
            new_status=Status.STATUS_FALSE_POSITIVE,
            new_priority=None,
            new_priority_changed=False,
            comment="comment",
            new_vex_justification="",
            new_vex_remediations=None,
            new_risk_acceptance_expiry_date=None,
        )
        set_potential_duplicate_both_ways(assessed)

        self._assert_propagated_and_not_flagged(groups)

    def _mark_as_duplicate(self, observation, duplicate):
        potential_duplicate = Potential_Duplicate.objects.get(
            observation=observation, potential_duplicate_observation=duplicate
        )
        observations_bulk_mark_duplicates(self.product, observation.pk, [potential_duplicate.pk])

    def test_mark_duplicates_updates_other_counterparts(self):
        observation, duplicate, other_counterpart = self._create_group(3)
        # Only the duplicate is paired with the other counterpart
        pair = [observation, other_counterpart]
        Potential_Duplicate.objects.filter(observation__in=pair, potential_duplicate_observation__in=pair).delete()

        self._mark_as_duplicate(observation, duplicate)

        self._assert_observations([duplicate], Status.STATUS_DUPLICATE, False)
        self._assert_observations(pair, Status.STATUS_OPEN, False)

    def test_mark_duplicates_approval_required_keeps_flags(self):
        self.product.assessments_need_approval = True
        self.product.save()
        observation, duplicate = self._create_group(2)

        self._mark_as_duplicate(observation, duplicate)

        self._assert_observations([observation, duplicate], Status.STATUS_OPEN, True)

    def test_mark_duplicates_missing_potential_duplicate(self):
        observations = self._create_group(3)
        existing, missing = Potential_Duplicate.objects.filter(observation=observations[0])
        missing_id = missing.pk
        missing.delete()

        with self.assertRaises(ValidationError) as e:
            observations_bulk_mark_duplicates(self.product, observations[0].pk, [existing.pk, missing_id])

        self.assertEqual("Some potential duplicates do not exist", e.exception.detail[0])
        self._assert_observations(observations, Status.STATUS_OPEN, True)

    def test_mark_duplicates_potential_duplicate_of_another_observation(self):
        observations = self._create_group(3)
        own = Potential_Duplicate.objects.get(
            observation=observations[0], potential_duplicate_observation=observations[1]
        )
        foreign = Potential_Duplicate.objects.get(
            observation=observations[1], potential_duplicate_observation=observations[2]
        )

        with self.assertRaises(ValidationError) as e:
            observations_bulk_mark_duplicates(self.product, observations[0].pk, [own.pk, foreign.pk])

        self.assertEqual("Some potential duplicates do not exist", e.exception.detail[0])
        self._assert_observations(observations, Status.STATUS_OPEN, True)

    @patch("application.core.services.observations_bulk_actions.user_is_allowed_assessment_approver", return_value=True)
    @patch("application.core.services.observations_bulk_actions.user_has_permission", return_value=True)
    @patch("application.core.services.observations_bulk_actions.get_current_user")
    @patch("application.core.services.assessment.get_current_user")
    def test_bulk_approval(self, assessment_user_mock, bulk_user_mock, _permission_mock, _approver_mock):
        self.product.assessments_need_approval = True
        self.product.save()
        assessed, counterpart = self._create_group(2)
        self._assess([assessed], Status.STATUS_FALSE_POSITIVE, self.product)
        approver = User.objects.create(username="bulk_approver@example.com", is_superuser=True)
        assessment_user_mock.return_value = approver
        bulk_user_mock.return_value = approver

        observation_logs_bulk_approval(
            Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            "",
            None,
            None,
            None,
            [Observation_Log.objects.get(observation=assessed).pk],
        )

        self._assert_observations([assessed], Status.STATUS_FALSE_POSITIVE, False)
        self._assert_observations([counterpart], Status.STATUS_OPEN, False)

    @patch("application.core.services.observations_bulk_actions.assessment_approval")
    @patch("application.core.models.Observation_Log.objects.select_for_update")
    def test_bulk_approval_locks_the_logs(self, select_for_update_mock, approval_mock):
        # SQLite ignores select_for_update(), so concurrent approvals cannot be exercised here
        select_for_update_mock.return_value = Observation_Log.objects.none()

        with self.assertRaises(ValidationError) as e:
            observation_logs_bulk_approval(Assessment_Status.ASSESSMENT_STATUS_APPROVED, "", None, None, None, [1])

        self.assertEqual("Some observation logs do not exist", e.exception.detail[0])
        select_for_update_mock.assert_called_once_with()
        approval_mock.assert_not_called()

    def _create_group_with_failed_security_gate(self):
        observations = self._create_group(4)
        self.product.security_gate_active = True
        self.product.security_gate_threshold_unknown = 2
        self.product.save()
        self.product.refresh_from_db()
        self.assertFalse(self.product.security_gate_passed)
        return observations

    def _assert_security_gate_passed_with_one_notification(self, notification_mock):
        self.assertEqual(1, notification_mock.call_count)
        self.product.refresh_from_db()
        self.assertTrue(self.product.security_gate_passed)

    def test_mark_duplicates_checks_security_gate_once(self):
        # The gate passes after the second of three duplicates
        observation, *_ = self._create_group_with_failed_security_gate()
        potential_duplicate_ids = list(
            Potential_Duplicate.objects.filter(observation=observation).values_list("pk", flat=True)
        )

        with patch(
            "application.core.services.security_gate.send_product_security_gate_notification"
        ) as notification_mock:
            observations_bulk_mark_duplicates(self.product, observation.pk, potential_duplicate_ids)

        self._assert_security_gate_passed_with_one_notification(notification_mock)

    @patch("application.core.services.observations_bulk_actions.user_is_allowed_assessment_approver", return_value=True)
    @patch("application.core.services.observations_bulk_actions.user_has_permission", return_value=True)
    @patch("application.core.services.observations_bulk_actions.get_current_user")
    @patch("application.core.services.assessment.get_current_user")
    def test_bulk_approval_checks_security_gate_once(
        self, assessment_user_mock, bulk_user_mock, _permission_mock, _approver_mock
    ):
        self.product.assessments_need_approval = True
        # The gate passes after the second of three approvals
        _, *assessed = self._create_group_with_failed_security_gate()
        self._assess(assessed, Status.STATUS_FALSE_POSITIVE, self.product)
        approver = User.objects.create(username="bulk_approver@example.com", is_superuser=True)
        assessment_user_mock.return_value = approver
        bulk_user_mock.return_value = approver

        with patch(
            "application.core.services.security_gate.send_product_security_gate_notification"
        ) as notification_mock:
            observation_logs_bulk_approval(
                Assessment_Status.ASSESSMENT_STATUS_APPROVED,
                "",
                None,
                None,
                None,
                list(Observation_Log.objects.filter(observation__in=assessed).values_list("pk", flat=True)),
            )

        self._assert_security_gate_passed_with_one_notification(notification_mock)

    def test_bulk_delete(self):
        for size, still_flagged in ((2, False), (3, True)):
            with self.subTest(size=size):
                deleted, *counterparts = self._create_group(size)

                observations_bulk_delete(self.product, [deleted.pk])

                self._assert_observations(counterparts, Status.STATUS_OPEN, still_flagged)

    def test_single_delete(self):
        self.addCleanup(global_request._requests.clear)
        deleted, counterpart = self._create_group(2)
        api_client = APIClient()
        api_client.force_authenticate(user=self.user)

        response = api_client.delete(f"/api/observations/{deleted.pk}/")

        self.assertEqual(204, response.status_code)
        self._assert_observations([counterpart], Status.STATUS_OPEN, False)
