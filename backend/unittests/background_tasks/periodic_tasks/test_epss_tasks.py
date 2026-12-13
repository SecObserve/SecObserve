from unittest.mock import patch

from application.background_tasks.models import Periodic_Task
from application.background_tasks.periodic_tasks.epss_tasks import task_import_epss
from application.background_tasks.types import Status
from application.commons.models import Settings
from application.rules.services.evaluator import EvaluationResult
from unittests.base_test_case import BaseTestCase


class TestEpssTasks(BaseTestCase):
    def _enable_rule_pass(self):
        settings = Settings.load()
        settings.feature_apply_rules_after_epss_import = True
        settings.save()

    # ---------------------------------------------------------------
    # task_import_epss
    # ---------------------------------------------------------------

    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_cvss_bt")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.epss_apply_observations")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_epss")
    def test_task_import_epss(self, mock_import_epss, mock_epss_apply_observations, mock_import_cvss_bt):
        mock_import_epss.return_value = "Imported 4 EPSS scores."
        mock_epss_apply_observations.return_value = (0, [])
        mock_import_cvss_bt.return_value = ("", [])

        # Execute
        task_import_epss()

        # Assert
        mock_import_epss.assert_called_once()
        mock_epss_apply_observations.assert_called_once()
        mock_import_cvss_bt.assert_called_once()

    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_cvss_bt")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.epss_apply_observations")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_epss")
    def test_task_import_epss_execution_order(
        self, mock_import_epss, mock_epss_apply_observations, mock_import_cvss_bt
    ):
        mock_import_epss.return_value = "Imported 4 EPSS scores."
        mock_epss_apply_observations.return_value = (0, [])
        mock_import_cvss_bt.return_value = ("", [])

        # Execute
        task_import_epss()

        # Assert - Check execution order
        self.assertEqual(mock_import_epss.call_count, 1)
        self.assertEqual(mock_epss_apply_observations.call_count, 1)
        self.assertEqual(mock_import_cvss_bt.call_count, 1)

        # Verify the order of execution
        mock_import_epss.assert_called_once()
        mock_epss_apply_observations.assert_called_once()
        mock_import_cvss_bt.assert_called_once()

    @patch("application.background_tasks.periodic_tasks.epss_tasks.apply_rules_to_enriched_observations")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_cvss_bt")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.epss_apply_observations")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_epss")
    def test_task_import_epss_applies_rules(
        self, mock_import_epss, mock_epss_apply_observations, mock_import_cvss_bt, mock_apply_rules
    ):
        self._enable_rule_pass()
        mock_import_epss.return_value = "Imported 4 EPSS scores."
        mock_epss_apply_observations.return_value = (2, [1, 2])
        mock_import_cvss_bt.return_value = ("cvss-bt done", [2, 3])
        mock_apply_rules.return_value = EvaluationResult(
            observations_processed=1500,
            observations_changed=12,
            observations_changed_data=100,
            observations_refresh_cycle=1400,
        )

        task_import_epss()

        mock_epss_apply_observations.assert_called_once_with(Settings.load().apply_rules_epss_step)
        mock_apply_rules.assert_called_once_with({1, 2, 3}, Settings.load().rule_refresh_cycle_days)
        periodic_task = Periodic_Task.objects.get(task="Import EPSS and cvss-bt")
        self.assertEqual(
            "Imported 4 EPSS scores.\n"
            "Applied EPSS scores to 2 observations.\n"
            "cvss-bt done\n"
            "Rules applied to 1500 observations (100 with changed data, 1400 in the refresh cycle), 12 changed.",
            periodic_task.message,
        )

    @patch("application.background_tasks.services.task_base.send_task_exception_notification")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.apply_rules_to_enriched_observations")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_cvss_bt")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.epss_apply_observations")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_epss")
    def test_task_import_epss_applies_rules_when_cvss_bt_fails(
        self, mock_import_epss, mock_epss_apply_observations, mock_import_cvss_bt, mock_apply_rules, mock_send
    ):
        self._enable_rule_pass()
        mock_import_epss.return_value = "Imported 4 EPSS scores."
        mock_epss_apply_observations.return_value = (2, [1, 2])
        mock_import_cvss_bt.side_effect = Exception("down")

        with self.assertRaises(Exception) as context:
            task_import_epss.call_local()

        self.assertEqual("down", str(context.exception))
        mock_apply_rules.assert_called_once_with({1, 2}, Settings.load().rule_refresh_cycle_days)
        periodic_task = Periodic_Task.objects.get(task="Import EPSS and cvss-bt")
        self.assertEqual(Status.STATUS_FAILURE, periodic_task.status)
        self.assertEqual("down", periodic_task.message)
        mock_send.assert_called_once()

    @patch("application.background_tasks.periodic_tasks.epss_tasks.apply_rules_to_enriched_observations")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_cvss_bt")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.epss_apply_observations")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_epss")
    def test_task_import_epss_without_rule_pass_when_disabled(
        self, mock_import_epss, mock_epss_apply_observations, mock_import_cvss_bt, mock_apply_rules
    ):
        mock_import_epss.return_value = "Imported 4 EPSS scores."
        mock_epss_apply_observations.return_value = (2, [1, 2])
        mock_import_cvss_bt.return_value = ("cvss-bt done", [2, 3])

        task_import_epss()

        mock_epss_apply_observations.assert_called_once()
        mock_apply_rules.assert_not_called()
        periodic_task = Periodic_Task.objects.get(task="Import EPSS and cvss-bt")
        self.assertEqual(
            "Imported 4 EPSS scores.\nApplied EPSS scores to 2 observations.\ncvss-bt done",
            periodic_task.message,
        )

    @patch("application.background_tasks.periodic_tasks.epss_tasks.apply_rules_to_enriched_observations")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_cvss_bt")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.epss_apply_observations")
    @patch("application.background_tasks.periodic_tasks.epss_tasks.import_epss")
    def test_task_import_epss_without_refresh_cycle(
        self, mock_import_epss, mock_epss_apply_observations, mock_import_cvss_bt, mock_apply_rules
    ):
        self._enable_rule_pass()
        settings = Settings.load()
        settings.rule_refresh_cycle_days = 0
        settings.save()
        mock_import_epss.return_value = "Imported 4 EPSS scores."
        mock_epss_apply_observations.return_value = (2, [1, 2])
        mock_import_cvss_bt.return_value = ("cvss-bt done", [2, 3])
        mock_apply_rules.return_value = EvaluationResult(observations_processed=3, observations_changed=1)

        task_import_epss()

        mock_apply_rules.assert_called_once_with({1, 2, 3}, 0)
        periodic_task = Periodic_Task.objects.get(task="Import EPSS and cvss-bt")
        self.assertIn("Rules applied to 3 observations, 1 changed.", periodic_task.message)
        self.assertNotIn("in the refresh cycle", periodic_task.message)
