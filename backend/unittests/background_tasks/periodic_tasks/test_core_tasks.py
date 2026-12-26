from unittest.mock import patch

from application.background_tasks.models import Periodic_Task
from application.background_tasks.periodic_tasks.core_tasks import (
    task_expire_risk_acceptances,
    task_housekeeping,
)
from application.background_tasks.services.task_base import PeriodicTaskError
from application.background_tasks.types import Status
from unittests.base_test_case import BaseTestCase


class TestCoreTasks(BaseTestCase):
    # ---------------------------------------------------------------
    # task_branch_housekeeping
    # ---------------------------------------------------------------

    @patch("application.background_tasks.periodic_tasks.core_tasks.delete_old_uploaded_files")
    @patch("application.background_tasks.periodic_tasks.core_tasks.resolve_interrupted_transfers")
    @patch("application.background_tasks.periodic_tasks.core_tasks.expire_due_invitations")
    @patch("application.background_tasks.periodic_tasks.core_tasks.delete_old_audit_events")
    @patch("application.background_tasks.periodic_tasks.core_tasks.delete_old_webhook_deliveries")
    @patch("application.background_tasks.periodic_tasks.core_tasks.delete_orphaned_product_notifications")
    @patch("application.background_tasks.periodic_tasks.core_tasks.housekeeping")
    def test_task_branch_housekeeping(
        self,
        mock_delete_inactive_branches,
        mock_delete_product_notifications,
        mock_delete_webhook_deliveries,
        mock_delete_audit_events,
        mock_expire_due_invitations,
        mock_resolve_interrupted_transfers,
        mock_delete_old_uploaded_files,
    ):
        # Setup
        mock_delete_inactive_branches.return_value = "Deleted 1 inactive branches in 2 products."
        mock_delete_product_notifications.return_value = 3
        mock_delete_webhook_deliveries.return_value = 4
        mock_delete_audit_events.return_value = 5
        mock_expire_due_invitations.return_value = 6
        mock_delete_old_uploaded_files.return_value = (7, 0)

        # Execute
        task_housekeeping()

        # Assert
        mock_delete_inactive_branches.assert_called_once()
        mock_delete_product_notifications.assert_called_once()
        mock_resolve_interrupted_transfers.assert_called_once()
        periodic_task = Periodic_Task.objects.get(task="Housekeeping")
        self.assertEqual(
            "Deleted 1 inactive branches in 2 products.\nDeleted 3 orphaned product notifications."
            "\nDeleted 4 old webhook deliveries.\nDeleted 5 old audit events.\nExpired 6 product invitations."
            "\nDeleted 7 old uploaded files.",
            periodic_task.message,
        )

    @patch("application.background_tasks.services.task_base.send_task_exception_notification")
    @patch("application.background_tasks.periodic_tasks.core_tasks.delete_old_uploaded_files")
    def test_task_housekeeping_fails_with_remaining_uploaded_files(self, mock_delete_old_uploaded_files, mock_send):
        mock_delete_old_uploaded_files.return_value = (7, 2)

        with self.assertRaises(PeriodicTaskError):
            task_housekeeping.call_local()

        periodic_task = Periodic_Task.objects.get(task="Housekeeping")
        self.assertEqual(Status.STATUS_FAILURE, periodic_task.status)
        self.assertTrue(periodic_task.message.startswith("2 old uploaded files could not be deleted, see log.\n"))
        mock_send.assert_called_once()

    # ---------------------------------------------------------------
    # task_expire_risk_acceptances
    # ---------------------------------------------------------------

    @patch("application.background_tasks.periodic_tasks.core_tasks.expire_risk_acceptances")
    def test_task_expire_risk_acceptances(self, mock_expire_risk_acceptances):
        # Execute
        task_expire_risk_acceptances()

        # Assert
        mock_expire_risk_acceptances.assert_called_once()
