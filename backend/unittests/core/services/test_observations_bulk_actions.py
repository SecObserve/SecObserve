from datetime import date
from itertools import permutations
from unittest.mock import call, patch

from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from application.access_control.models import User
from application.core.models import Observation, Potential_Duplicate, Product
from application.core.services.observations_bulk_actions import (
    _check_observations,
    observations_bulk_assessment,
    observations_bulk_delete,
)
from application.core.types import Severity, Status, VEX_Justification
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
        self.product_1.save.assert_called_once()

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


class TestObservationsBulkAssessmentPotentialDuplicates(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.parser = Parser.objects.create(name="parser_for_bulk_assessment", type="SCA", source="File")
        self.product = Product.objects.create(name="product_for_bulk_assessment")

        # User of the observation logs, as there is no request
        self.user = User.objects.create(username="bulk_assessment@example.com", is_superuser=True)

    def _create_group(self, size, product=None, assessment_status="", has_potential_duplicates=True):
        """Observations that are all potential duplicates of each other"""
        observations = [
            Observation.objects.create(
                product=product or self.product,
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
