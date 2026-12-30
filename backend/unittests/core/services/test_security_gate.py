from unittest.mock import patch

from django.utils import timezone

from application.commons.models import Settings
from application.core.models import Observation, Product
from application.core.queries.observation import (
    count_active_observations_by_product_and_priority,
)
from application.core.services.security_gate import (
    SEVERITIES,
    SEVERITY_TITLES,
    check_security_gate,
    check_security_gate_observation,
    check_security_gates,
    evaluate_security_gate,
    get_security_gate_priority_thresholds,
    get_security_gate_thresholds,
)
from application.core.types import Severity, Status
from application.import_observations.models import Parser
from application.import_observations.types import Parser_Source, Parser_Type
from unittests.base_test_case import BaseTestCase
from unittests.core.observation_fixtures import ObservationFixtureMixin


class TestCheckSecurityGate(BaseTestCase):
    @classmethod
    def setUpTestData(cls):
        cls.parser = Parser.objects.create(
            name="parser", type=Parser_Type.TYPE_MANUAL, source=Parser_Source.SOURCE_MANUAL
        )

    def setUp(self):
        super().setUp()
        self.notification_mock = self._patch("send_product_security_gate_notification")
        self.emit_mock = self._patch("emit_security_gate_event")

    def _patch(self, name):
        patcher = patch(f"application.core.services.security_gate.{name}")
        self.addCleanup(patcher.stop)
        return patcher.start()

    def _create_observations(self, product, severity, number=2):
        for index in range(number):
            Observation.objects.create(
                title=f"{severity}_{index}",
                product=product,
                parser=self.parser,
                parser_severity=SEVERITY_TITLES[severity],
                parser_status=Status.STATUS_OPEN,
                import_last_seen=timezone.now(),
            )

    @staticmethod
    def _thresholds(exceeded_severity=None):
        # 2 observations exceed only the threshold of the given severity
        return {
            f"security_gate_threshold_{severity}": 1 if severity == exceeded_severity else 3 for severity in SEVERITIES
        }

    def _assert_check(self, product, expected, changed):
        self.notification_mock.reset_mock()
        self.emit_mock.reset_mock()

        check_security_gate(product)

        self.assertIs(product.security_gate_passed, expected)
        self.assertNotIn("security_gate_passed", product.get_dirty_fields())
        self.assertIs(Product.objects.get(pk=product.pk).security_gate_passed, expected)
        if changed:
            self.notification_mock.assert_called_once_with(product)
            self.emit_mock.assert_called_once_with(product)
        else:
            self.notification_mock.assert_not_called()
            self.emit_mock.assert_not_called()

    def test_product_group_is_rejected(self):
        with self.assertRaises(ValueError):
            check_security_gate(Product(is_product_group=True))

    def test_disabled_unchanged(self):
        product = Product.objects.create(name="product", security_gate_active=False)

        self._assert_check(product, None, changed=False)

    def test_disabled_and_changed(self):
        product = Product.objects.create(name="product", security_gate_passed=True, security_gate_active=False)

        self._assert_check(product, None, changed=True)
        self._assert_check(product, None, changed=False)

    def test_disabled_and_changed_product_group(self):
        product_group = Product.objects.create(name="group", is_product_group=True, security_gate_active=False)
        product = Product.objects.create(
            name="product", product_group=product_group, security_gate_passed=True, security_gate_active=True
        )

        self._assert_check(product, None, changed=True)

    def test_exceeded_threshold_of_product(self):
        for severity in SEVERITIES:
            with self.subTest(severity=severity):
                product = Product.objects.create(
                    name=severity, security_gate_passed=True, security_gate_active=True, **self._thresholds(severity)
                )
                self._create_observations(product, severity)

                self._assert_check(product, False, changed=True)
                self._assert_check(product, False, changed=False)

    def test_exceeded_threshold_of_product_group(self):
        for severity in SEVERITIES:
            with self.subTest(severity=severity):
                product_group = Product.objects.create(
                    name=f"group_{severity}",
                    is_product_group=True,
                    security_gate_active=True,
                    **self._thresholds(severity),
                )
                product = Product.objects.create(
                    name=severity, product_group=product_group, security_gate_passed=True, security_gate_active=False
                )
                self._create_observations(product, severity)

                self._assert_check(product, False, changed=True)

    @patch("application.commons.models.Settings.load")
    def test_exceeded_threshold_of_settings(self, mock_settings_load):
        for severity in SEVERITIES:
            with self.subTest(severity=severity):
                mock_settings_load.return_value = Settings(**self._thresholds(severity))
                product = Product.objects.create(name=severity, security_gate_passed=True)
                self._create_observations(product, severity)

                self._assert_check(product, False, changed=True)

    def test_no_exceeded_threshold_of_product(self):
        product = Product.objects.create(
            name="product", security_gate_passed=True, security_gate_active=True, **self._thresholds()
        )
        for severity in SEVERITIES:
            self._create_observations(product, severity)

        self._assert_check(product, True, changed=False)

    @patch("application.commons.models.Settings.load")
    def test_no_exceeded_threshold_of_settings(self, mock_settings_load):
        mock_settings_load.return_value = Settings(**self._thresholds())
        product = Product.objects.create(name="product", security_gate_passed=True)
        for severity in SEVERITIES:
            self._create_observations(product, severity)

        self._assert_check(product, True, changed=False)

    def test_threshold_changed_during_an_import(self):
        # (result before the import, result of the import, new threshold, correct result for 2 observations)
        for before, imported, threshold, expected in ((True, False, 3, True), (False, True, 1, False)):
            with self.subTest(threshold=threshold):
                product = Product.objects.create(
                    name=f"product_{threshold}", security_gate_active=True, security_gate_passed=before
                )
                self._create_observations(product, "critical")
                stale_product = Product.objects.get(pk=product.pk)
                Product.objects.filter(pk=product.pk).update(security_gate_passed=imported)

                stale_product.security_gate_threshold_critical = threshold
                stale_product.save()

                self.assertIs(Product.objects.get(pk=product.pk).security_gate_passed, expected)

    def test_import_uses_thresholds_changed_in_the_meantime(self):
        product = Product.objects.create(
            name="product", security_gate_active=True, security_gate_passed=True, security_gate_threshold_critical=0
        )
        self._create_observations(product, "critical")
        Product.objects.filter(pk=product.pk).update(security_gate_threshold_critical=3)

        self._assert_check(product, True, changed=False)

    def test_outdated_instance_is_corrected_without_notification(self):
        product = Product.objects.create(name="product", security_gate_active=False, security_gate_passed=True)
        Product.objects.filter(pk=product.pk).update(security_gate_passed=None)

        self._assert_check(product, None, changed=False)


class TestCheckSecurityGateObservation(BaseTestCase):
    @patch("application.core.services.security_gate.check_security_gate")
    def test_check_security_gate_observation_same_branch(self, mock):
        self.product_1.repository_default_branch = self.branch_1
        self.observation_1.branch = self.branch_1

        check_security_gate_observation(self.observation_1)
        mock.assert_called_with(self.product_1)

    @patch("application.core.services.security_gate.check_security_gate")
    def test_check_security_gate_observation_no_branch(self, mock):
        self.product_1.repository_default_branch = None
        self.observation_1.branch = None

        check_security_gate_observation(self.observation_1)
        mock.assert_called_with(self.product_1)

    @patch("application.core.services.security_gate.check_security_gate")
    def test_check_security_gate_observation_different_branch(self, mock):
        self.product_1.repository_default_branch = self.branch_1
        self.observation_1.branch = self.branch_2

        check_security_gate_observation(self.observation_1)
        mock.assert_not_called()


class TestGetSecurityGateThresholds(BaseTestCase):
    def test_thresholds_disabled_for_product(self):
        self.assertIsNone(get_security_gate_thresholds(Product(security_gate_active=False)))

    def test_thresholds_disabled_for_product_group(self):
        product_group = Product(is_product_group=True, security_gate_active=False)
        product = Product(product_group=product_group, security_gate_active=True)

        self.assertIsNone(get_security_gate_thresholds(product))

    def test_thresholds_of_product(self):
        product = Product(
            security_gate_active=True,
            security_gate_threshold_critical=1,
            security_gate_threshold_high=2,
        )

        self.assertEqual(
            {"critical": 1, "high": 2, "medium": 0, "low": 0, "none": 0, "unknown": 0},
            get_security_gate_thresholds(product),
        )

    def test_thresholds_of_product_group(self):
        product_group = Product(
            is_product_group=True,
            security_gate_active=True,
            security_gate_threshold_critical=1,
        )
        product = Product(
            product_group=product_group,
            security_gate_active=False,
            security_gate_threshold_critical=9,
        )

        self.assertEqual(
            {"critical": 1, "high": 0, "medium": 0, "low": 0, "none": 0, "unknown": 0},
            get_security_gate_thresholds(product),
        )

    @patch("application.commons.models.Settings.load")
    def test_thresholds_of_settings(self, mock_settings_load):
        settings = Settings()
        settings.security_gate_threshold_critical = 5
        mock_settings_load.return_value = settings

        thresholds = get_security_gate_thresholds(Product())

        self.assertIsNotNone(thresholds)
        self.assertEqual(5, thresholds["critical"])

    @patch("application.commons.models.Settings.load")
    def test_thresholds_disabled_in_settings(self, mock_settings_load):
        mock_settings_load.return_value = Settings(security_gate_active=False)

        self.assertIsNone(get_security_gate_thresholds(Product()))


class TestEvaluateSecurityGate(BaseTestCase):
    def setUp(self):
        super().setUp()

        self.thresholds = {severity: 1 for severity in SEVERITIES}
        for severity in SEVERITIES:
            setattr(self.branch_1, f"active_{severity}_observation_count", 1)

    def test_evaluate_at_thresholds(self):
        self.assertTrue(evaluate_security_gate(self.branch_1, self.thresholds))

    def test_evaluate_above_threshold(self):
        self.branch_1.active_low_observation_count = 2

        self.assertFalse(evaluate_security_gate(self.branch_1, self.thresholds))

    def test_evaluate_without_counts(self):
        with self.assertRaises(ValueError):
            evaluate_security_gate(self.branch_2, self.thresholds)


class TestCheckSecurityGates(BaseTestCase):
    @patch("application.core.services.security_gate.send_product_security_gate_notification")
    def test_check_security_gates(self, notification_mock):
        settings = Settings.load()
        settings.security_gate_active = True
        settings.security_gate_threshold_critical = 0
        settings.save()
        parser = Parser.objects.create(name="parser", type=Parser_Type.TYPE_MANUAL, source=Parser_Source.SOURCE_MANUAL)
        product_failed = Product.objects.create(name="failed")
        Observation.objects.create(
            title="critical",
            product=product_failed,
            parser=parser,
            parser_severity=Severity.SEVERITY_CRITICAL,
            parser_status=Status.STATUS_OPEN,
            import_last_seen=timezone.now(),
        )
        product_passed = Product.objects.create(name="passed")
        product_without_gate = Product.objects.create(name="without gate", security_gate_active=False)

        # Settings, products, the observation counts of all products, the saves of the 2 changed products
        # and the webhook lookup of each of them
        with self.assertNumQueries(7):
            check_security_gates(
                Product.objects.filter(pk__in=[product_failed.pk, product_passed.pk, product_without_gate.pk])
            )

        self.assertFalse(Product.objects.get(pk=product_failed.pk).security_gate_passed)
        self.assertTrue(Product.objects.get(pk=product_passed.pk).security_gate_passed)
        self.assertIsNone(Product.objects.get(pk=product_without_gate.pk).security_gate_passed)
        self.assertEqual(2, notification_mock.call_count)


class TestSecurityGatePriorityThresholds(ObservationFixtureMixin, BaseTestCase):
    def setUp(self):
        super().setUp()
        # BaseTestCase does not put product_1 into product_group_1
        self.product_group_1.is_product_group = True
        self.product_group_1.save()
        self.product_1.product_group = self.product_group_1

    def test_priority_thresholds_from_product_group(self):
        self.product_group_1.security_gate_active = True
        self.product_group_1.security_gate_priority_thresholds = [{"priority": 1, "threshold": 0}]
        self.product_1.security_gate_active = True
        self.product_1.security_gate_priority_thresholds = [{"priority": 2, "threshold": 9}]

        self.assertEqual(get_security_gate_priority_thresholds(self.product_1), {1: 0})

    def test_priority_thresholds_from_product_when_group_is_null(self):
        self.product_group_1.security_gate_active = None
        self.product_1.security_gate_active = True
        self.product_1.security_gate_priority_thresholds = [{"priority": 2, "threshold": 9}]

        self.assertEqual(get_security_gate_priority_thresholds(self.product_1), {2: 9})

    def test_priority_thresholds_from_settings_and_none_without_gate(self):
        settings = Settings.load()
        settings.security_gate_priority_thresholds = [{"priority": 1, "threshold": 3}]
        self.product_group_1.security_gate_active = None
        self.product_1.security_gate_active = None
        self.assertEqual(get_security_gate_priority_thresholds(self.product_1, settings), {1: 3})

        self.product_1.security_gate_active = False
        self.assertIsNone(get_security_gate_priority_thresholds(self.product_1, settings))

    def test_evaluate_fails_on_priority_threshold(self):
        for severity in SEVERITIES:
            setattr(self.product_1, f"active_{severity}_observation_count", 0)
        self._observation("p1", priority=1)
        thresholds = {severity: 99999 for severity in SEVERITIES}

        self.assertTrue(evaluate_security_gate(self.product_1, thresholds, {}))
        self.assertFalse(evaluate_security_gate(self.product_1, thresholds, {1: 0}))
        self.assertTrue(evaluate_security_gate(self.product_1, thresholds, {2: 0}))

    @patch("application.core.services.security_gate.send_product_security_gate_notification")
    @patch(
        "application.core.services.security_gate.count_active_observations_by_product_and_priority",
        wraps=count_active_observations_by_product_and_priority,
    )
    def test_check_security_gates_counts_priorities_once_per_batch(self, count_mock, notification_mock):
        self.product_1.security_gate_active = True
        for severity in SEVERITIES:
            setattr(self.product_1, f"security_gate_threshold_{severity}", 99999)
        self.product_1.security_gate_priority_thresholds = [{"priority": 1, "threshold": 0}]
        self.product_1.save()
        self._observation("p1", priority=1)

        check_security_gates(Product.objects.filter(pk=self.product_1.pk))

        count_mock.assert_called_once()
        self.assertEqual([product.pk for product in count_mock.call_args[0][0]], [self.product_1.pk])
        self.product_1.refresh_from_db()
        self.assertFalse(self.product_1.security_gate_passed)
