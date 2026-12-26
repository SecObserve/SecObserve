from datetime import timedelta
from unittest.mock import ANY, MagicMock, patch

import requests
from django.db import OperationalError
from django.utils import timezone
from huey import SKIPPED
from huey.contrib.djhuey import HUEY

from application.background_tasks.models import Periodic_Task
from application.background_tasks.periodic_tasks.import_observations_tasks import (
    OSV_DELTA_SCAN_KEY,
    OSV_DELTA_SCAN_OUTAGE_KEY,
    OSV_DELTA_SCAN_TASK_NAME,
    OSV_IMPORT_TASK_NAME,
    OSV_SCAN_RUN_KEY,
    OSV_SCAN_TASK_NAME,
    OSVScanRun,
    flush_lost_osv_scan_run,
    task_api_import,
    task_osv_delta_scan,
    task_osv_scan_product,
    task_osv_scan_summary,
    task_retry_uploaded_files,
)
from application.background_tasks.types import Status
from application.commons.models import Settings
from application.core.models import Product
from unittests.base_test_case import BaseTestCase

TASK_NAME = "Import observations from API configurations, OSV and VulnerableCode"


def _create_product(name: str, osv: bool = True, vulnerablecode: bool = True) -> Product:
    return Product.objects.create(
        name=name,
        osv_enabled=osv,
        automatic_osv_scanning_enabled=osv,
        vulnerablecode_enabled=vulnerablecode,
        automatic_vulnerablecode_scanning_enabled=vulnerablecode,
    )


def _get_osv_scan_run() -> Periodic_Task:
    return Periodic_Task.objects.filter(task=OSV_SCAN_TASK_NAME).latest("start_time")


def _http_error(status_code: int) -> requests.HTTPError:
    response = requests.Response()
    response.status_code = status_code
    return requests.HTTPError(f"{status_code} Error", response=response)


class TestImportObservationsTasks(BaseTestCase):
    def _get_task(self) -> Periodic_Task:
        return Periodic_Task.objects.filter(task=TASK_NAME).latest("start_time")

    def _get_task_message(self) -> str:
        # so_periodic_task swallows the return value of the task and stores it on the Periodic_Task
        # entry, so the composed message can only be asserted through the database.
        return self._get_task().message

    # ---------------------------------------------------------------
    # task_api_import
    # ---------------------------------------------------------------

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.VulnerableCodeScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.api_import_observations")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Api_Configuration.objects.filter")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_all_enabled(
        self,
        mock_settings_load,
        mock_api_config_filter,
        mock_api_import_observations,
        mock_scan_product_osv,
        mock_scan_product_vc,
    ):
        # Setup
        # Mock settings
        settings = Settings()
        settings.feature_automatic_api_import = True
        settings.feature_automatic_osv_scanning = True
        settings.feature_automatic_vulnerablecode_scanning = True
        settings.vulnerablecode_base_url = "http://vulnerablecode.example.com"
        mock_settings_load.return_value = settings

        # Mock API configurations
        mock_api_config = MagicMock()
        mock_api_config.automatic_import_branch = self.branch_1
        mock_api_config.automatic_import_service = self.service_1
        mock_api_config.automatic_import_docker_image_name_tag = "image:tag"
        mock_api_config.automatic_import_endpoint_url = "https://example.com"
        mock_api_config.automatic_import_kubernetes_cluster = "cluster1"
        mock_api_config_filter.return_value = [mock_api_config]

        product = _create_product("product_osv_vulnerablecode")
        _create_product("product_none", osv=False, vulnerablecode=False)

        # Mock import results
        mock_api_import_observations.return_value = (1, 2, 3)  # new, updated, resolved
        mock_scan_product_osv.return_value = (4, 5, 6)  # new, updated, resolved
        mock_scan_product_vc.return_value = (7, 8, 9)  # new, updated, resolved

        # Execute
        task_api_import()

        # Assert
        # Check settings were loaded 3 times (once for API import, once for OSV and once for deleting old entries)
        # self.assertEqual(mock_settings_load.call_count, 3)

        # Check API import was called with correct parameters
        mock_api_config_filter.assert_called_once_with(automatic_import_enabled=True)
        mock_api_import_observations.assert_called_once()
        api_import_params = mock_api_import_observations.call_args[0][0]
        self.assertEqual(api_import_params.api_configuration, mock_api_config)
        self.assertEqual(api_import_params.branch, mock_api_config.automatic_import_branch)
        self.assertEqual(api_import_params.service_name, mock_api_config.automatic_import_service.name)
        self.assertEqual(
            api_import_params.docker_image_name_tag, mock_api_config.automatic_import_docker_image_name_tag
        )
        self.assertEqual(api_import_params.endpoint_url, mock_api_config.automatic_import_endpoint_url)
        self.assertEqual(api_import_params.kubernetes_cluster, mock_api_config.automatic_import_kubernetes_cluster)

        # Check VulnerableCode scanning was called, and OSV scanning by the enqueued task
        mock_scan_product_vc.assert_called_once_with(product, set_branch_last_import=True)
        mock_scan_product_osv.assert_called_once_with(product, set_branch_last_import=True)
        self.assertEqual("Scanned 1 of 1 products.", _get_osv_scan_run().message)

        # Check the composed message
        self.assertEqual(
            "Imported observations for 1 products from API configurations."
            "\nImported observations for 1 products from VulnerableCode scanning."
            "\nEnqueued OSV scanning for 1 products.",
            self._get_task_message(),
        )

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.VulnerableCodeScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.api_import_observations")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Api_Configuration.objects.filter")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_api_disabled(
        self,
        mock_settings_load,
        mock_api_config_filter,
        mock_api_import_observations,
        mock_scan_product_osv,
        mock_scan_product_vc,
    ):
        # Setup
        # Mock settings
        settings = Settings()
        settings.feature_automatic_api_import = False
        settings.feature_automatic_osv_scanning = True
        settings.feature_automatic_vulnerablecode_scanning = True
        settings.vulnerablecode_base_url = "http://vulnerablecode.example.com"
        mock_settings_load.return_value = settings

        product = _create_product("product_osv_vulnerablecode")

        # Mock import results
        mock_scan_product_osv.return_value = (4, 5, 6)  # new, updated, resolved
        mock_scan_product_vc.return_value = (7, 8, 9)  # new, updated, resolved

        # Execute
        task_api_import()

        # Assert
        # Check API import was not called
        mock_api_config_filter.assert_not_called()
        mock_api_import_observations.assert_not_called()

        # Check OSV and VulnerableCode scanning was called
        mock_scan_product_osv.assert_called_once_with(product, set_branch_last_import=True)
        mock_scan_product_vc.assert_called_once_with(product, set_branch_last_import=True)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.VulnerableCodeScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_automatic_scans_dont_keep_branches_active(
        self, mock_settings_load, mock_scan_product_osv, mock_scan_product_vc
    ):
        settings = Settings()
        settings.feature_automatic_api_import = False
        settings.feature_automatic_vulnerablecode_scanning = True
        settings.vulnerablecode_base_url = "http://vulnerablecode.example.com"
        settings.branch_housekeeping_automatic_scans_keep_active = False
        mock_settings_load.return_value = settings
        product = _create_product("product_osv_vulnerablecode")
        mock_scan_product_osv.return_value = (4, 5, 6)
        mock_scan_product_vc.return_value = (7, 8, 9)

        task_api_import()

        mock_scan_product_osv.assert_called_once_with(product, set_branch_last_import=False)
        mock_scan_product_vc.assert_called_once_with(product, set_branch_last_import=False)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.VulnerableCodeScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.api_import_observations")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Product.objects.filter")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Api_Configuration.objects.filter")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_osv_disabled(
        self,
        mock_settings_load,
        mock_api_config_filter,
        mock_product_filter,
        mock_api_import_observations,
        mock_scan_product_osv,
        mock_scan_product_vc,
    ):
        # Setup
        # Mock settings
        settings = Settings()
        settings.feature_automatic_api_import = True
        settings.feature_automatic_osv_scanning = False
        settings.feature_automatic_vulnerablecode_scanning = True
        settings.vulnerablecode_base_url = "http://vulnerablecode.example.com"
        mock_settings_load.return_value = settings

        # Mock API configurations
        mock_api_config = MagicMock()
        mock_api_config_filter.return_value = [mock_api_config]

        # Mock products
        mock_product = MagicMock()
        mock_product_filter.return_value = [mock_product]

        # Mock import results
        mock_api_import_observations.return_value = (1, 2, 3)  # new, updated, resolved
        mock_scan_product_vc.return_value = (7, 8, 9)  # new, updated, resolved

        # Execute
        task_api_import()

        # Assert
        # Check API import was called
        mock_api_config_filter.assert_called_once_with(automatic_import_enabled=True)
        mock_api_import_observations.assert_called_once()

        # Check OSV scanning was not called, but VulnerableCode scanning was
        mock_product_filter.assert_called_once_with(
            vulnerablecode_enabled=True, automatic_vulnerablecode_scanning_enabled=True
        )
        mock_scan_product_osv.assert_not_called()
        mock_scan_product_vc.assert_called_once_with(mock_product, set_branch_last_import=True)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.VulnerableCodeScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.api_import_observations")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Api_Configuration.objects.filter")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_vulnerablecode_disabled(
        self,
        mock_settings_load,
        mock_api_config_filter,
        mock_api_import_observations,
        mock_scan_product_osv,
        mock_scan_product_vc,
    ):
        # Setup
        # Mock settings
        settings = Settings()
        settings.feature_automatic_api_import = True
        settings.feature_automatic_osv_scanning = True
        settings.feature_automatic_vulnerablecode_scanning = False
        settings.vulnerablecode_base_url = "http://vulnerablecode.example.com"
        mock_settings_load.return_value = settings

        # Mock API configurations
        mock_api_config = MagicMock()
        mock_api_config_filter.return_value = [mock_api_config]

        product = _create_product("product_osv_vulnerablecode")

        # Mock import results
        mock_api_import_observations.return_value = (1, 2, 3)  # new, updated, resolved
        mock_scan_product_osv.return_value = (4, 5, 6)  # new, updated, resolved

        # Execute
        task_api_import()

        # Assert
        # Check API import was called
        mock_api_config_filter.assert_called_once_with(automatic_import_enabled=True)
        mock_api_import_observations.assert_called_once()

        # Check VulnerableCode scanning was not called, but OSV scanning was
        mock_scan_product_vc.assert_not_called()
        mock_scan_product_osv.assert_called_once_with(product, set_branch_last_import=True)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.VulnerableCodeScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.api_import_observations")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Api_Configuration.objects.filter")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_vulnerablecode_no_base_url(
        self,
        mock_settings_load,
        mock_api_config_filter,
        mock_api_import_observations,
        mock_scan_product_osv,
        mock_scan_product_vc,
    ):
        # Setup
        # Mock settings
        settings = Settings()
        settings.feature_automatic_api_import = True
        settings.feature_automatic_osv_scanning = True
        settings.feature_automatic_vulnerablecode_scanning = True
        settings.vulnerablecode_base_url = ""
        mock_settings_load.return_value = settings

        # Mock API configurations
        mock_api_config = MagicMock()
        mock_api_config_filter.return_value = [mock_api_config]

        product = _create_product("product_osv_vulnerablecode")

        # Mock import results
        mock_api_import_observations.return_value = (1, 2, 3)  # new, updated, resolved
        mock_scan_product_osv.return_value = (4, 5, 6)  # new, updated, resolved

        # Execute
        task_api_import()

        # Assert
        # Check API import was called
        mock_api_config_filter.assert_called_once_with(automatic_import_enabled=True)
        mock_api_import_observations.assert_called_once()

        # Check VulnerableCode scanning was not called, but OSV scanning was
        mock_scan_product_vc.assert_not_called()
        mock_scan_product_osv.assert_called_once_with(product, set_branch_last_import=True)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.handle_task_exception")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.api_import_observations")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Api_Configuration.objects.filter")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_api_exception_handling(
        self,
        mock_settings_load,
        mock_api_config_filter,
        mock_api_import_observations,
        mock_handle_task_exception,
    ):
        # Setup
        # Mock settings
        settings = Settings()
        settings.feature_automatic_api_import = True
        settings.feature_automatic_osv_scanning = False
        settings.feature_automatic_vulnerablecode_scanning = False
        mock_settings_load.return_value = settings

        # Mock API configurations
        mock_api_config = MagicMock()
        mock_api_config_filter.return_value = [mock_api_config]

        # Mock API import to raise exception
        test_exception = Exception("Test API import exception")
        mock_api_import_observations.side_effect = test_exception

        # Execute
        task_api_import()

        # Assert
        # Check exception was handled
        mock_handle_task_exception.assert_called_once_with(test_exception, product=mock_api_config.product)

        # Check the task is marked as failed, although the remaining imports have been executed
        self.assertEqual(Status.STATUS_FAILURE, self._get_task().status)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.send_task_exception_notification")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_osv_exception_handling(
        self,
        mock_settings_load,
        mock_scan_product,
        mock_send_task_exception_notification,
    ):
        # Setup
        # Mock settings
        settings = Settings()
        settings.feature_automatic_api_import = False
        settings.feature_automatic_osv_scanning = True
        settings.feature_automatic_vulnerablecode_scanning = False
        mock_settings_load.return_value = settings

        _create_product("product_osv")

        # Mock scan_product to raise exception
        test_exception = Exception("Test OSV scanning exception")
        mock_scan_product.side_effect = test_exception

        # Execute
        task_api_import()

        # Assert
        # Check the exception was notified by the summary of the run
        mock_send_task_exception_notification.assert_called_once_with(
            function="task_osv_scan_product", arguments=None, user=None, exception=ANY
        )
        self.assertEqual(
            "OSV scanning failed for 1 of 1 products:\nproduct_osv: Test OSV scanning exception",
            str(mock_send_task_exception_notification.call_args.kwargs["exception"]),
        )
        osv_scan_run = _get_osv_scan_run()
        self.assertEqual(Status.STATUS_FAILURE, osv_scan_run.status)
        self.assertEqual("Scanned 0 of 1 products, 1 failed.", osv_scan_run.message)

        # A failed OSV scan fails the summary of its run, not the task that has enqueued it
        self.assertEqual(Status.STATUS_SUCCESS, self._get_task().status)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.handle_task_exception")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.VulnerableCodeScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Product.objects.filter")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_vulnerablecode_exception_handling(
        self,
        mock_settings_load,
        mock_product_filter,
        mock_scan_product,
        mock_handle_task_exception,
    ):
        # Setup
        # Mock settings
        settings = Settings()
        settings.feature_automatic_api_import = False
        settings.feature_automatic_osv_scanning = False
        settings.feature_automatic_vulnerablecode_scanning = True
        settings.vulnerablecode_base_url = "http://vulnerablecode.example.com"
        mock_settings_load.return_value = settings

        # Mock products
        mock_product = MagicMock()
        mock_product_filter.return_value = [mock_product]

        # Mock scan_product to raise exception
        test_exception = Exception("Test VulnerableCode scanning exception")
        mock_scan_product.side_effect = test_exception

        # Execute
        task_api_import()

        # Assert
        # Check exception was handled
        mock_handle_task_exception.assert_called_once_with(test_exception, product=mock_product)

        # Check the failed imports are counted with the VulnerableCode counter
        self.assertIn("\nVulnerableCode scanning failed for 1 products.", self._get_task_message())

        # Check the task is marked as failed, although the remaining imports have been executed
        self.assertEqual(Status.STATUS_FAILURE, self._get_task().status)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.send_task_exception_notification")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.handle_task_exception")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.VulnerableCodeScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.api_import_observations")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Api_Configuration.objects.filter")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_all_failed(
        self,
        mock_settings_load,
        mock_api_config_filter,
        mock_api_import_observations,
        mock_scan_product_osv,
        mock_scan_product_vc,
        mock_handle_task_exception,
        mock_send_task_exception_notification,
    ):
        # Setup
        # Mock settings
        settings = Settings()
        settings.feature_automatic_api_import = True
        settings.feature_automatic_osv_scanning = True
        settings.feature_automatic_vulnerablecode_scanning = True
        settings.vulnerablecode_base_url = "http://vulnerablecode.example.com"
        mock_settings_load.return_value = settings

        # Mock API configurations
        mock_api_config = MagicMock()
        mock_api_config_filter.return_value = [mock_api_config]

        _create_product("product_osv_vulnerablecode")

        # Mock every stage to raise an exception
        mock_api_import_observations.side_effect = Exception("Test API import exception")
        mock_scan_product_osv.side_effect = Exception("Test OSV scanning exception")
        mock_scan_product_vc.side_effect = Exception("Test VulnerableCode scanning exception")

        # Execute
        task_api_import()

        # Assert
        # Check every exception was handled, the one of OSV scanning by the enqueued task
        self.assertEqual(2, mock_handle_task_exception.call_count)
        mock_send_task_exception_notification.assert_called_once()

        # A failed OSV scan fails its own task, not the one that has enqueued it
        message = self._get_task_message()
        self.assertIn("\nAPI import failed for 1 configurations.", message)
        self.assertIn("\nVulnerableCode scanning failed for 1 products.", message)
        self.assertNotIn("OSV scanning failed", message)

        self.assertEqual(Status.STATUS_FAILURE, self._get_task().status)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.api_import_observations")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Api_Configuration.objects.filter")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_task_api_import_no_service(
        self,
        mock_settings_load,
        mock_api_config_filter,
        mock_api_import_observations,
    ):
        # Setup
        # Mock settings
        settings = Settings()
        settings.feature_automatic_api_import = True
        settings.feature_automatic_osv_scanning = False
        settings.feature_automatic_vulnerablecode_scanning = False
        mock_settings_load.return_value = settings

        # Mock API configuration without a service
        mock_api_config = MagicMock()
        mock_api_config.automatic_import_service = None
        mock_api_config_filter.return_value = [mock_api_config]

        # Mock import results
        mock_api_import_observations.return_value = (1, 2, 3)  # new, updated, resolved

        # Execute
        task_api_import()

        # Assert
        # Check the service name defaults to an empty string
        mock_api_import_observations.assert_called_once()
        api_import_params = mock_api_import_observations.call_args[0][0]
        self.assertEqual("", api_import_params.service_name)


class TestTaskOSVScanProduct(BaseTestCase):
    def _task(self, retries: int) -> MagicMock:
        task = MagicMock()
        task.retries = retries
        return task

    def test_priority_below_default(self):
        # Huey dequeues tasks with a higher priority first, all other tasks have the default priority 0
        self.assertLess(task_osv_scan_product.s(1, "run").priority, 0)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner")
    def test_scan(self, mock_osv_scanner):
        product = _create_product("product_osv")
        mock_osv_scanner.return_value.scan_product.return_value = (1, 2, 3)  # new, updated, resolved

        with self.assertLogs("secobserve.import_observations", level="INFO") as logs:
            task_osv_scan_product.call_local(product.pk, "run")

        mock_osv_scanner.assert_called_once_with("run")
        mock_osv_scanner.return_value.scan_product.assert_called_once_with(product, set_branch_last_import=True)
        self.assertIn("OSV scanning - product_osv: 1 new, 2 updated, 3 resolved", logs.output[0])

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    def test_product_deleted(self, mock_scan_product):
        product = _create_product("product_osv")
        product_id = product.pk
        product.delete()

        task_osv_scan_product.call_local(product_id, "run")

        mock_scan_product.assert_not_called()

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    def test_product_disabled(self, mock_scan_product):
        product_manual = Product.objects.create(
            name="product_osv_manual", osv_enabled=True, automatic_osv_scanning_enabled=False
        )
        product_no_osv = Product.objects.create(
            name="product_no_osv", osv_enabled=False, automatic_osv_scanning_enabled=True
        )

        task_osv_scan_product.call_local(product_manual.pk, "run")
        task_osv_scan_product.call_local(product_no_osv.pk, "run")

        mock_scan_product.assert_not_called()

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_feature_disabled(self, mock_settings_load, mock_scan_product):
        settings = Settings()
        settings.feature_automatic_osv_scanning = False
        mock_settings_load.return_value = settings
        product = _create_product("product_osv")

        task_osv_scan_product.call_local(product.pk, "run")

        mock_scan_product.assert_not_called()

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    def test_transient_error_is_retried(self, mock_scan_product):
        product = _create_product("product_osv")
        for test_exception in (_http_error(503), _http_error(429), requests.ConnectionError(), OperationalError()):
            mock_scan_product.side_effect = test_exception
            task = self._task(retries=2)

            with self.assertRaises(Exception) as context:
                task_osv_scan_product.call_local(product.pk, "run", task=task)

            self.assertIs(test_exception, context.exception)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    def test_other_error_is_not_retried(self, mock_scan_product):
        product = _create_product("product_osv")
        for test_exception in (_http_error(404), Exception("Test OSV scanning exception")):
            mock_scan_product.side_effect = test_exception

            result = task_osv_scan_product.call_local(product.pk, "run", task=self._task(retries=2))

            self.assertEqual(f"product_osv: {test_exception}", result)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    def test_last_attempt(self, mock_scan_product):
        product = _create_product("product_osv")
        mock_scan_product.side_effect = _http_error(503)

        result = task_osv_scan_product.call_local(product.pk, "run", task=self._task(retries=0))

        self.assertEqual("product_osv: 503 Error", result)


class TestTaskOSVScanSummary(BaseTestCase):
    def setUp(self):
        super().setUp()
        HUEY.delete(OSV_SCAN_RUN_KEY)
        self.start_time = timezone.now() - timedelta(hours=1)

    def tearDown(self):
        # A run left in the store would stop the OSV scans of the following tests
        HUEY.delete(OSV_SCAN_RUN_KEY)
        super().tearDown()

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.release_run_cache")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.send_task_exception_notification")
    def test_success(self, mock_send_task_exception_notification, mock_release_run_cache):
        HUEY.put(OSV_SCAN_RUN_KEY, OSVScanRun("run", self.start_time, 2))

        task_osv_scan_summary.call_local("run", self.start_time, [None, None])

        osv_scan_run = _get_osv_scan_run()
        self.assertEqual(Status.STATUS_SUCCESS, osv_scan_run.status)
        self.assertEqual("Scanned 2 of 2 products.", osv_scan_run.message)
        self.assertEqual(self.start_time, osv_scan_run.start_time)
        self.assertGreaterEqual(osv_scan_run.duration, 3600000)
        mock_send_task_exception_notification.assert_not_called()
        self.assertIsNone(HUEY.get(OSV_SCAN_RUN_KEY, peek=True))
        mock_release_run_cache.assert_called_once_with("run")

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.send_task_exception_notification")
    def test_failures(self, mock_send_task_exception_notification):
        failures = [f"product_{i}: 503 Error" for i in range(22)]

        task_osv_scan_summary.call_local("run", self.start_time, [None, SKIPPED] + failures)

        osv_scan_run = _get_osv_scan_run()
        self.assertEqual(Status.STATUS_FAILURE, osv_scan_run.status)
        self.assertEqual("Scanned 1 of 24 products, 22 failed, 1 not scanned.", osv_scan_run.message)
        mock_send_task_exception_notification.assert_called_once()
        message = str(mock_send_task_exception_notification.call_args.kwargs["exception"])
        self.assertTrue(message.startswith("OSV scanning failed for 22 of 24 products:\nproduct_0: 503 Error\n"))
        self.assertTrue(message.endswith("\nproduct_19: 503 Error\n... and 2 more"))

    def test_keeps_the_key_of_another_run(self):
        HUEY.put(OSV_SCAN_RUN_KEY, OSVScanRun("other_run", self.start_time, 2))

        task_osv_scan_summary.call_local("run", self.start_time, [None])

        self.assertEqual("other_run", HUEY.get(OSV_SCAN_RUN_KEY, peek=True).run_id)

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.send_task_exception_notification")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_unfinished_run(self, mock_settings_load, mock_scan_product, mock_send_task_exception_notification):
        settings = Settings()
        settings.feature_automatic_api_import = False
        settings.feature_automatic_osv_scanning = True
        settings.feature_automatic_vulnerablecode_scanning = False
        mock_settings_load.return_value = settings
        mock_scan_product.return_value = (0, 0, 0)
        _create_product("product_osv")
        start_time = timezone.now() - timedelta(hours=21)
        HUEY.put(OSV_SCAN_RUN_KEY, OSVScanRun("lost_run", start_time, 5))

        task_api_import()

        unfinished_run = Periodic_Task.objects.get(task=OSV_SCAN_TASK_NAME, start_time=start_time)
        self.assertEqual(Status.STATUS_FAILURE, unfinished_run.status)
        self.assertEqual(
            "Did not finish, some scans of the 5 products were lost when the background tasks stopped.",
            unfinished_run.message,
        )
        mock_send_task_exception_notification.assert_called_once()
        self.assertEqual(
            "OSV scanning: Did not finish, some scans of the 5 products were lost when the background tasks stopped.",
            str(mock_send_task_exception_notification.call_args.kwargs["exception"]),
        )
        self.assertEqual("Scanned 1 of 1 products.", _get_osv_scan_run().message)
        self.assertIsNone(HUEY.get(OSV_SCAN_RUN_KEY, peek=True))

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.OSVScanner.scan_product")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.Settings.load")
    def test_younger_run_is_not_enqueued_again(self, mock_settings_load, mock_scan_product):
        settings = Settings()
        settings.feature_automatic_api_import = False
        settings.feature_automatic_osv_scanning = True
        settings.feature_automatic_vulnerablecode_scanning = False
        mock_settings_load.return_value = settings
        _create_product("product_osv")
        HUEY.put(OSV_SCAN_RUN_KEY, OSVScanRun("running_run", self.start_time, 5))

        task_api_import()

        mock_scan_product.assert_not_called()
        self.assertFalse(Periodic_Task.objects.filter(task=OSV_SCAN_TASK_NAME).exists())
        self.assertEqual("running_run", HUEY.get(OSV_SCAN_RUN_KEY, peek=True).run_id)
        self.assertIn(
            "OSV scanning of the previous run is still in progress.",
            Periodic_Task.objects.filter(task=TASK_NAME).latest("start_time").message,
        )


class TestFlushLostOSVScanRun(BaseTestCase):
    def setUp(self):
        super().setUp()
        HUEY.delete(OSV_SCAN_RUN_KEY)

    def tearDown(self):
        # A run left in the store would stop the OSV scans of the following tests
        HUEY.delete(OSV_SCAN_RUN_KEY)
        super().tearDown()

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.send_task_exception_notification")
    def test_lost_run_is_reported_and_released(self, mock_send_task_exception_notification):
        start_time = timezone.now() - timedelta(hours=21)
        HUEY.put(OSV_SCAN_RUN_KEY, OSVScanRun("lost_run", start_time, 5))

        result = flush_lost_osv_scan_run()

        self.assertTrue(result)
        lost_run = Periodic_Task.objects.get(task=OSV_SCAN_TASK_NAME, start_time=start_time)
        self.assertEqual(Status.STATUS_FAILURE, lost_run.status)
        self.assertEqual(
            "Did not finish, some scans of the 5 products were lost when the background tasks stopped.",
            lost_run.message,
        )
        self.assertIsNone(lost_run.duration)
        mock_send_task_exception_notification.assert_called_once()
        exception = mock_send_task_exception_notification.call_args.kwargs["exception"]
        self.assertEqual(
            "OSV scanning: Did not finish, some scans of the 5 products were lost when the background tasks stopped.",
            str(exception),
        )
        self.assertIsNone(HUEY.get(OSV_SCAN_RUN_KEY, peek=True))

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.send_task_exception_notification")
    def test_young_run_is_flushed(self, mock_send_task_exception_notification):
        # A run left in the store is always lost at container startup, its age is not checked
        start_time = timezone.now()
        HUEY.put(OSV_SCAN_RUN_KEY, OSVScanRun("young_run", start_time, 5))

        result = flush_lost_osv_scan_run()

        self.assertTrue(result)
        self.assertIsNone(HUEY.get(OSV_SCAN_RUN_KEY, peek=True))

    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.send_task_exception_notification")
    def test_no_run_is_not_an_error(self, mock_send_task_exception_notification):
        result = flush_lost_osv_scan_run()

        self.assertFalse(result)
        self.assertFalse(Periodic_Task.objects.filter(task=OSV_SCAN_TASK_NAME).exists())
        mock_send_task_exception_notification.assert_not_called()


TASKS = "application.background_tasks.periodic_tasks.import_observations_tasks"


class TestTaskOSVDeltaScan(BaseTestCase):
    def setUp(self):
        super().setUp()
        HUEY.delete(OSV_DELTA_SCAN_KEY)
        HUEY.delete(OSV_DELTA_SCAN_OUTAGE_KEY)
        HUEY.delete(OSV_SCAN_RUN_KEY)
        self.addCleanup(HUEY.delete, OSV_DELTA_SCAN_KEY)
        self.addCleanup(HUEY.delete, OSV_DELTA_SCAN_OUTAGE_KEY)
        self.addCleanup(HUEY.delete, OSV_SCAN_RUN_KEY)

        self.delta_product_1 = _create_product("delta_1", vulnerablecode=False)
        self.delta_product_2 = _create_product("delta_2", vulnerablecode=False)
        self.now = timezone.now()
        self.t0 = self.now - timedelta(hours=2)
        self.t1 = self.now - timedelta(minutes=10)

        self.settings = Settings(feature_automatic_osv_scanning=True, feature_automatic_osv_delta_scanning=True)
        self.mock_settings_load = patch(f"{TASKS}.Settings.load", return_value=self.settings).start()
        self.mock_index = patch(f"{TASKS}.get_component_index", return_value={"django": {"PyPI": {1}}}).start()
        self.mock_read = patch(
            f"{TASKS}.read_changed_records", return_value=([("PyPI/GHSA-1", self.t1)], self.t1)
        ).start()
        self.mock_match = patch(f"{TASKS}.get_changed_product_ids", return_value={self.delta_product_1.pk}).start()
        self.mock_scan = patch(f"{TASKS}.OSVScanner.scan_product", return_value=(0, 0, 0)).start()
        self.mock_handle_task_exception = patch(f"{TASKS}.handle_task_exception").start()
        patch(f"{TASKS}.timezone.now", return_value=self.now).start()
        self.addCleanup(patch.stopall)

    def _get_task(self) -> Periodic_Task:
        return Periodic_Task.objects.filter(task=OSV_DELTA_SCAN_TASK_NAME).latest("start_time", "id")

    def _match_both_products(self) -> None:
        self.mock_match.return_value = {self.delta_product_1.pk, self.delta_product_2.pk}

    def _state(self) -> tuple:
        return HUEY.get(OSV_DELTA_SCAN_KEY, peek=True)

    def _put_state(self, watermark, rows=frozenset(), pending=(), failed=frozenset()) -> None:
        HUEY.put(OSV_DELTA_SCAN_KEY, (watermark, rows, pending, failed))

    def test_osv_delta_scan_scans_matched_products_and_moves_watermark(self):
        self._put_state(self.t0)

        task_osv_delta_scan()

        self.mock_read.assert_called_once_with(self.t0 - timedelta(hours=1), {"PyPI"})
        self.mock_scan.assert_called_once_with(self.delta_product_1, set_branch_last_import=ANY)
        self.assertEqual((self.t1, frozenset({("PyPI/GHSA-1", self.t1)}), (), frozenset()), self._state())
        self.assertEqual(Status.STATUS_SUCCESS, self._get_task().status)
        self.assertEqual("Read 1 changed OSV records, scanned 1 products.", self._get_task().message)

    def test_osv_delta_scan_stores_only_rows_of_the_overlap_window(self):
        old_row = ("PyPI/GHSA-1", self.t1 - timedelta(hours=2))
        self.mock_read.return_value = ([("PyPI/GHSA-2", self.t1), old_row], self.t1)

        task_osv_delta_scan()

        self.assertEqual((self.t1, frozenset({("PyPI/GHSA-2", self.t1)}), (), frozenset()), self._state())

    def test_osv_delta_scan_stores_no_rows_above_limit(self):
        rows = [(f"PyPI/GHSA-{i}", self.t1) for i in range(501)]
        self.mock_read.return_value = (rows, self.t1)

        task_osv_delta_scan()

        self.assertEqual((self.t1, frozenset(), (), frozenset()), self._state())

    def test_osv_delta_scan_does_not_move_watermark_into_the_future(self):
        future = self.now + timedelta(days=10)
        self.mock_read.return_value = ([("PyPI/GHSA-1", future)], future)

        task_osv_delta_scan()

        self.assertEqual(self.now, self._state()[0])

    def test_osv_delta_scan_skips_rows_of_previous_run(self):
        t2 = self.now - timedelta(minutes=1)
        self._put_state(self.t1, frozenset({("PyPI/GHSA-1", self.t1)}))
        self.mock_read.return_value = ([("PyPI/GHSA-2", t2), ("PyPI/GHSA-1", self.t1)], t2)

        task_osv_delta_scan()

        self.mock_match.assert_called_once_with(["PyPI/GHSA-2"], ANY)
        self.assertEqual(frozenset({("PyPI/GHSA-2", t2), ("PyPI/GHSA-1", self.t1)}), self._state()[1])

    def test_osv_delta_scan_keeps_rows_of_directories_without_new_rows(self):
        rows = [("Maven/GHSA-9", self.t1), ("PyPI/GHSA-1", self.t1)]
        self._put_state(self.t1, frozenset({("PyPI/GHSA-1", self.t1)}))
        self.mock_read.return_value = (rows, self.t1)

        task_osv_delta_scan()

        self.mock_match.assert_called_once_with(["Maven/GHSA-9"], ANY)
        self.assertEqual(frozenset(rows), self._state()[1])

    def test_osv_delta_scan_first_run_reads_last_day(self):
        task_osv_delta_scan()

        self.mock_read.assert_called_once_with(self.now - timedelta(days=1, hours=1), ANY)

    def test_osv_delta_scan_clamps_old_watermark_to_last_day(self):
        self._put_state(self.now - timedelta(days=5))

        task_osv_delta_scan()

        self.mock_read.assert_called_once_with(self.now - timedelta(days=1, hours=1), ANY)

    def test_osv_delta_scan_disabled_without_delta_flag(self):
        self.settings.feature_automatic_osv_delta_scanning = False
        HUEY.put(OSV_DELTA_SCAN_OUTAGE_KEY, (self.t0, False))

        task_osv_delta_scan()

        self.mock_read.assert_not_called()
        self.assertEqual("OSV delta scanning is disabled in settings.", self._get_task().message)
        self.assertIsNone(HUEY.get(OSV_DELTA_SCAN_OUTAGE_KEY, peek=True))

    def test_osv_delta_scan_skipped_while_nightly_run_key_set(self):
        self._put_state(self.t0, pending=(self.delta_product_1.pk,), failed=frozenset({self.delta_product_1.pk}))
        HUEY.put(OSV_SCAN_RUN_KEY, OSVScanRun("run", self.now, 2))
        HUEY.put(OSV_DELTA_SCAN_OUTAGE_KEY, (self.t0, False))

        task_osv_delta_scan()

        self.mock_read.assert_not_called()
        # The nightly run scans the pending products
        self.assertEqual((self.t0, frozenset(), (), frozenset()), self._state())
        self.assertIsNone(HUEY.get(OSV_DELTA_SCAN_OUTAGE_KEY, peek=True))

    def test_osv_delta_scan_skipped_while_nightly_task_running(self):
        Periodic_Task.objects.create(task=OSV_IMPORT_TASK_NAME, start_time=self.now, status=Status.STATUS_RUNNING)

        task_osv_delta_scan()

        self.mock_read.assert_not_called()

    def test_osv_delta_scan_stops_when_nightly_starts(self):
        self._put_state(self.t0)
        self._match_both_products()

        def start_nightly(product, **kwargs):
            HUEY.put(OSV_SCAN_RUN_KEY, OSVScanRun("run", self.now, 2))
            return 0, 0, 0

        self.mock_scan.side_effect = start_nightly

        task_osv_delta_scan()

        self.assertEqual(1, self.mock_scan.call_count)
        # The nightly run scans the remaining products
        self.assertEqual((self.t1, frozenset({("PyPI/GHSA-1", self.t1)}), (), frozenset()), self._state())

    def test_osv_delta_scan_keeps_watermark_when_reading_fails(self):
        self._put_state(self.t0)
        self.mock_read.side_effect = requests.HTTPError("500 Server Error")

        task_osv_delta_scan()

        self.assertEqual(Status.STATUS_FAILURE, self._get_task().status)
        self.assertEqual((self.t0, frozenset(), (), frozenset()), self._state())

    def test_osv_delta_scan_skips_run_when_bucket_unavailable(self):
        self._put_state(self.t0)
        self.mock_read.side_effect = requests.ConnectionError("storage.googleapis.com unreachable")

        task_osv_delta_scan()

        self.assertEqual(Status.STATUS_SUCCESS, self._get_task().status)
        self.assertTrue(self._get_task().message.startswith("Skipped after a transient error"))
        self.assertEqual((self.t0, frozenset(), (), frozenset()), self._state())

    def test_osv_delta_scan_stops_on_transient_error_before_any_success(self):
        self._match_both_products()
        self.mock_scan.side_effect = requests.ConnectionError("api.osv.dev unreachable")

        task_osv_delta_scan()

        self.assertEqual(1, self.mock_scan.call_count)
        self.assertEqual(Status.STATUS_SUCCESS, self._get_task().status)
        self.assertIn("while scanning delta_1", self._get_task().message)
        self.assertEqual((self.delta_product_1.pk, self.delta_product_2.pk), self._state()[2])
        self.assertEqual(frozenset({self.delta_product_1.pk}), self._state()[3])

    def test_osv_delta_scan_retries_product_with_transient_error_in_next_run(self):
        self._match_both_products()
        self.mock_scan.side_effect = [(0, 0, 0), requests.ConnectionError("read timeout")]

        task_osv_delta_scan()

        self.assertEqual(Status.STATUS_SUCCESS, self._get_task().status)
        self.assertEqual((self.delta_product_2.pk,), self._state()[2])
        self.assertEqual(frozenset({self.delta_product_2.pk}), self._state()[3])
        self.assertIsNone(HUEY.get(OSV_DELTA_SCAN_OUTAGE_KEY, peek=True))

    def test_osv_delta_scan_stops_on_second_transient_error_in_a_row(self):
        delta_product_3 = _create_product("delta_3", vulnerablecode=False)
        self.mock_match.return_value = {self.delta_product_1.pk, self.delta_product_2.pk, delta_product_3.pk}
        self.mock_scan.side_effect = [(0, 0, 0), requests.ConnectionError("down"), requests.ConnectionError("down")]

        task_osv_delta_scan()

        self.assertEqual(3, self.mock_scan.call_count)
        self.assertEqual((self.delta_product_2.pk, delta_product_3.pk), self._state()[2])
        self.assertEqual(frozenset({self.delta_product_2.pk, delta_product_3.pk}), self._state()[3])

    def test_osv_delta_scan_leaves_pending_product_failing_again_to_nightly(self):
        self._put_state(self.t0, pending=(self.delta_product_2.pk,), failed=frozenset({self.delta_product_2.pk}))
        self.mock_scan.side_effect = [(0, 0, 0), requests.ConnectionError("read timeout")]

        task_osv_delta_scan()

        self.assertEqual(
            [self.delta_product_1, self.delta_product_2], [call.args[0] for call in self.mock_scan.call_args_list]
        )
        self.mock_handle_task_exception.assert_not_called()
        self.assertEqual(Status.STATUS_SUCCESS, self._get_task().status)
        self.assertEqual((), self._state()[2])
        self.assertEqual(frozenset(), self._state()[3])

    def test_osv_delta_scan_leaves_lone_pending_product_failing_again_to_nightly(self):
        self._put_state(self.t0, pending=(self.delta_product_1.pk,), failed=frozenset({self.delta_product_1.pk}))
        self.mock_match.return_value = set()
        self.mock_scan.side_effect = requests.ConnectionError("read timeout")

        task_osv_delta_scan()

        self.assertEqual((), self._state()[2])
        self.assertEqual(frozenset(), self._state()[3])
        self.assertIsNone(HUEY.get(OSV_DELTA_SCAN_OUTAGE_KEY, peek=True))

    def test_osv_delta_scan_stops_when_two_pending_products_fail_again(self):
        self._put_state(
            self.t0,
            pending=(self.delta_product_1.pk, self.delta_product_2.pk),
            failed=frozenset({self.delta_product_1.pk, self.delta_product_2.pk}),
        )
        self.mock_match.return_value = set()
        self.mock_scan.side_effect = requests.ConnectionError("api.osv.dev unreachable")

        task_osv_delta_scan()

        self.assertEqual(2, self.mock_scan.call_count)
        self.assertEqual((self.delta_product_2.pk,), self._state()[2])
        self.assertEqual(frozenset({self.delta_product_2.pk}), self._state()[3])
        self.assertEqual((self.now, False), HUEY.get(OSV_DELTA_SCAN_OUTAGE_KEY, peek=True))

    def test_osv_delta_scan_does_not_keep_failed_product(self):
        self._match_both_products()
        self.mock_scan.side_effect = [Exception("boom"), requests.ConnectionError("api.osv.dev unreachable")]

        task_osv_delta_scan()

        self.mock_handle_task_exception.assert_called_once()
        self.assertEqual(Status.STATUS_FAILURE, self._get_task().status)
        self.assertEqual((self.delta_product_2.pk,), self._state()[2])

    def test_osv_delta_scan_scans_failed_products_after_new_ones(self):
        self._put_state(self.t0, pending=(self.delta_product_1.pk,), failed=frozenset({self.delta_product_1.pk}))
        self.mock_match.return_value = {self.delta_product_2.pk}

        task_osv_delta_scan()

        self.assertEqual(
            [self.delta_product_2, self.delta_product_1], [call.args[0] for call in self.mock_scan.call_args_list]
        )
        self.assertEqual((), self._state()[2])
        self.assertEqual(frozenset(), self._state()[3])

    def test_osv_delta_scan_starts_outage_on_first_transient_error(self):
        self.mock_read.side_effect = requests.ConnectionError("storage.googleapis.com unreachable")

        task_osv_delta_scan()

        self.assertEqual(Status.STATUS_SUCCESS, self._get_task().status)
        self.assertEqual((self.now, False), HUEY.get(OSV_DELTA_SCAN_OUTAGE_KEY, peek=True))

    def test_osv_delta_scan_ignores_old_watermark_for_outage(self):
        self._put_state(self.now - timedelta(hours=7))
        self.mock_read.side_effect = requests.ConnectionError("storage.googleapis.com unreachable")

        task_osv_delta_scan()

        self.assertEqual(Status.STATUS_SUCCESS, self._get_task().status)
        self.assertEqual((self.now, False), HUEY.get(OSV_DELTA_SCAN_OUTAGE_KEY, peek=True))

    def test_osv_delta_scan_notifies_long_outage_once(self):
        outage_start = self.now - timedelta(hours=7)
        HUEY.put(OSV_DELTA_SCAN_OUTAGE_KEY, (outage_start, False))
        self.mock_read.side_effect = requests.ConnectionError("storage.googleapis.com unreachable")

        task_osv_delta_scan()

        self.assertEqual(Status.STATUS_FAILURE, self._get_task().status)
        self.assertIn("storage.googleapis.com and api.osv.dev", self._get_task().message)
        self.assertEqual((outage_start, True), HUEY.get(OSV_DELTA_SCAN_OUTAGE_KEY, peek=True))

        task_osv_delta_scan()

        self.assertEqual(Status.STATUS_SUCCESS, self._get_task().status)

    def test_osv_delta_scan_notifies_long_outage_during_scans_and_keeps_products(self):
        HUEY.put(OSV_DELTA_SCAN_OUTAGE_KEY, (self.now - timedelta(hours=7), False))
        self.mock_scan.side_effect = requests.ConnectionError("api.osv.dev unreachable")

        task_osv_delta_scan()

        self.assertEqual(Status.STATUS_FAILURE, self._get_task().status)
        self.assertEqual((self.delta_product_1.pk,), self._state()[2])

    def test_osv_delta_scan_names_the_database_for_other_transient_errors(self):
        HUEY.put(OSV_DELTA_SCAN_OUTAGE_KEY, (self.now - timedelta(hours=7), False))
        self.mock_index.side_effect = OperationalError("database is locked")

        task_osv_delta_scan()

        self.assertIn("Check the connection to the database.", self._get_task().message)

    def test_osv_delta_scan_ends_outage_after_successful_run(self):
        HUEY.put(OSV_DELTA_SCAN_OUTAGE_KEY, (self.now - timedelta(hours=7), True))

        task_osv_delta_scan()

        self.assertIsNone(HUEY.get(OSV_DELTA_SCAN_OUTAGE_KEY, peek=True))

    def test_osv_delta_scan_leaves_large_directory_to_nightly(self):
        self._put_state(self.t0)
        self.mock_match.return_value = {self.delta_product_1.pk}
        self.mock_read.return_value = (
            [("PyPI/GHSA-1", self.t1)] + [(f"Ubuntu/GHSA-{i}", self.t1) for i in range(2)],
            self.t1,
        )

        with patch(f"{TASKS}.OSV_DELTA_SCAN_MAX_RECORDS", 1):
            task_osv_delta_scan()

        self.mock_match.assert_called_once_with(["PyPI/GHSA-1"], ANY)
        self.assertEqual(1, self.mock_scan.call_count)
        self.assertEqual((self.t1, frozenset({("PyPI/GHSA-1", self.t1)}), (), frozenset()), self._state())
        self.assertEqual(
            "Read 1 changed OSV records, scanned 1 products. Left 2 changed OSV records of Ubuntu to the nightly scan.",
            self._get_task().message,
        )

    def test_osv_delta_scan_smallest_directories_are_processed_first(self):
        self._put_state(self.t0, pending=(self.delta_product_2.pk,))
        self.mock_match.return_value = {self.delta_product_1.pk}
        self.mock_read.return_value = (
            [(f"npm/GHSA-{i}", self.t1) for i in range(2)]
            + [(f"Maven/GHSA-{i}", self.t1) for i in range(2)]
            + [("PyPI/GHSA-1", self.t1)],
            self.t1,
        )

        with patch(f"{TASKS}.OSV_DELTA_SCAN_MAX_RECORDS", 3):
            task_osv_delta_scan()

        paths = self.mock_match.call_args.args[0]
        self.assertEqual(["Maven/GHSA-0", "Maven/GHSA-1", "PyPI/GHSA-1"], paths)
        self.assertEqual(2, self.mock_scan.call_count)
        self.assertEqual(self.t1, self._state()[0])
        self.assertIn(
            "Left 2 changed OSV records of npm to the nightly scan.",
            self._get_task().message,
        )

    def test_osv_delta_scan_leaves_biggest_directory_to_nightly_when_first_by_name(self):
        self._put_state(self.t0)
        self.mock_match.return_value = {self.delta_product_1.pk}
        self.mock_read.return_value = (
            [(f"Alpine/GHSA-{i}", self.t1) for i in range(3)]
            + [(f"Maven/GHSA-{i}", self.t1) for i in range(2)]
            + [("PyPI/GHSA-1", self.t1)],
            self.t1,
        )

        with patch(f"{TASKS}.OSV_DELTA_SCAN_MAX_RECORDS", 3):
            task_osv_delta_scan()

        self.assertEqual(["Maven/GHSA-0", "Maven/GHSA-1", "PyPI/GHSA-1"], self.mock_match.call_args.args[0])
        self.assertIn("Left 3 changed OSV records of Alpine to the nightly scan.", self._get_task().message)

    def test_osv_delta_scan_does_not_store_rows_of_left_out_directory(self):
        self._put_state(self.t0)
        self.mock_match.return_value = {self.delta_product_1.pk}
        self.mock_read.return_value = (
            [(f"Ubuntu/GHSA-{i}", self.t1) for i in range(3)] + [(f"PyPI/GHSA-{i}", self.t1) for i in range(2)],
            self.t1,
        )

        with patch(f"{TASKS}.OSV_DELTA_SCAN_MAX_RECORDS", 2):
            task_osv_delta_scan()

        self.assertEqual(frozenset({("PyPI/GHSA-0", self.t1), ("PyPI/GHSA-1", self.t1)}), self._state()[1])
        self.assertIn("Left 3 changed OSV records of Ubuntu to the nightly scan.", self._get_task().message)

    def test_osv_delta_scan_leaves_all_records_to_nightly_and_scans_pending_products(self):
        self._put_state(self.t0, pending=(self.delta_product_1.pk,))
        self.mock_read.return_value = ([("Ubuntu/GHSA-1", self.t1)], self.t1)

        with patch(f"{TASKS}.OSV_DELTA_SCAN_MAX_RECORDS", 0):
            task_osv_delta_scan()

        self.mock_match.assert_called_once_with([], ANY)
        self.assertEqual(1, self.mock_scan.call_count)
        self.assertEqual(self.delta_product_1, self.mock_scan.call_args.args[0])
        self.assertEqual((self.t1, frozenset(), (), frozenset()), self._state())
        self.assertIn("Left 1 changed OSV records of Ubuntu to the nightly scan.", self._get_task().message)

    def test_osv_delta_scan_time_limit_keeps_remaining_products_pending(self):
        self._put_state(self.t0)
        self._match_both_products()

        def now():
            return self.now + timedelta(minutes=46) if self.mock_scan.call_count else self.now

        with patch(f"{TASKS}.timezone.now", side_effect=now):
            task_osv_delta_scan()

        self.assertEqual(1, self.mock_scan.call_count)
        self.assertEqual((self.delta_product_2.pk,), self._state()[2])
        self.assertEqual(frozenset(), self._state()[3])
        self.assertIn(
            "Read 1 changed OSV records, scanned 1 products. 1 products are scanned by the next run.",
            self._get_task().message,
        )

        self.mock_match.return_value = set()
        with patch(f"{TASKS}.timezone.now", return_value=self.now + timedelta(hours=1)):
            task_osv_delta_scan()

        self.assertEqual(2, self.mock_scan.call_count)
        self.assertEqual(self.delta_product_2, self.mock_scan.call_args_list[1].args[0])
        self.assertEqual((), self._state()[2])
        self.assertEqual(frozenset(), self._state()[3])

    def test_osv_delta_scan_scans_products_out_of_time_first_after_bulk_update(self):
        self._put_state(self.t0)
        rows = [(f"PyPI/GHSA-{i}", self.t1) for i in range(501)]
        self.mock_read.return_value = (rows, self.t1)
        self._match_both_products()

        # Every scan takes longer than the time limit of a run
        with patch(
            f"{TASKS}.timezone.now", side_effect=lambda: self.now + timedelta(minutes=46) * self.mock_scan.call_count
        ):
            task_osv_delta_scan()
            task_osv_delta_scan()

        self.assertEqual(
            [self.delta_product_1, self.delta_product_2], [call.args[0] for call in self.mock_scan.call_args_list]
        )
        self.assertEqual(501, len(self.mock_match.call_args.args[0]))

    def test_osv_delta_scan_scans_longest_waiting_product_first(self):
        delta_product_3 = _create_product("delta_3", vulnerablecode=False)
        self.mock_match.return_value = {self.delta_product_1.pk, self.delta_product_2.pk, delta_product_3.pk}

        # Every scan takes longer than the time limit of a run, and all products have new changes in every run
        with patch(
            f"{TASKS}.timezone.now", side_effect=lambda: self.now + timedelta(minutes=46) * self.mock_scan.call_count
        ):
            for _ in range(4):
                task_osv_delta_scan()

        self.assertEqual(
            [self.delta_product_1, self.delta_product_2, delta_product_3, self.delta_product_1],
            [call.args[0] for call in self.mock_scan.call_args_list],
        )
        self.assertEqual((self.delta_product_2.pk, delta_product_3.pk), self._state()[2])

    @patch(f"{TASKS}.OSV_DELTA_SCAN_MAX_STORED_PRODUCTS", 1)
    def test_osv_delta_scan_leaves_products_above_limit_to_nightly(self):
        self._put_state(self.t0, pending=(self.delta_product_2.pk,))

        task_osv_delta_scan()

        self.assertEqual([self.delta_product_2], [call.args[0] for call in self.mock_scan.call_args_list])
        self.assertEqual((), self._state()[2])
        self.assertEqual(
            "Read 1 changed OSV records, scanned 1 products. Left 1 products to the nightly scan.",
            self._get_task().message,
        )

    def test_osv_delta_scan_keeps_product_out_of_time_after_first_transient_error(self):
        self._put_state(self.t0, pending=(self.delta_product_1.pk, self.delta_product_2.pk))
        self.mock_match.return_value = set()
        self.mock_scan.side_effect = [(0, 0, 0), requests.ConnectionError("read timeout")]

        task_osv_delta_scan()

        self.assertEqual((self.delta_product_2.pk,), self._state()[2])
        self.assertEqual(frozenset({self.delta_product_2.pk}), self._state()[3])

    def test_osv_delta_scan_product_failing_first_does_not_block_the_others(self):
        self._match_both_products()

        def scan(product, **kwargs):
            if product == self.delta_product_1:
                raise requests.ConnectionError("read timeout")
            return 0, 0, 0

        self.mock_scan.side_effect = scan
        task_osv_delta_scan()

        self.mock_match.return_value = set()
        task_osv_delta_scan()

        self.assertEqual(
            [self.delta_product_1, self.delta_product_2, self.delta_product_1],
            [call.args[0] for call in self.mock_scan.call_args_list],
        )
        self.assertEqual((), self._state()[2])
        self.assertEqual(frozenset(), self._state()[3])

    def test_osv_delta_scan_product_killing_the_process_does_not_block_the_others(self):
        self._match_both_products()

        def scan(product, **kwargs):
            if product == self.delta_product_1:
                raise SystemExit
            return 0, 0, 0

        self.mock_scan.side_effect = scan
        with self.assertRaises(SystemExit):
            task_osv_delta_scan()
        self.assertEqual((self.delta_product_1.pk, self.delta_product_2.pk), self._state()[2])
        self.assertEqual(frozenset({self.delta_product_1.pk}), self._state()[3])

        self.mock_match.return_value = set()
        with self.assertRaises(SystemExit):
            task_osv_delta_scan()

        self.assertEqual(
            [self.delta_product_1, self.delta_product_2, self.delta_product_1],
            [call.args[0] for call in self.mock_scan.call_args_list],
        )
        self.assertEqual((), self._state()[2])
        self.assertEqual(frozenset(), self._state()[3])

    def test_osv_delta_scan_reads_state_of_older_version(self):
        HUEY.put(OSV_DELTA_SCAN_KEY, (self.t0, frozenset(), frozenset({self.delta_product_2.pk})))

        task_osv_delta_scan()

        self.assertEqual(
            [self.delta_product_2, self.delta_product_1],
            [call.args[0] for call in self.mock_scan.call_args_list],
        )
        self.assertEqual(4, len(self._state()))

    def test_osv_delta_scan_skips_product_disabled_during_run(self):
        self._match_both_products()

        def scan(product, **kwargs):
            Product.objects.filter(pk=self.delta_product_2.pk).update(osv_enabled=False)
            return 0, 0, 0

        self.mock_scan.side_effect = scan
        task_osv_delta_scan()

        self.assertEqual([self.delta_product_1], [call.args[0] for call in self.mock_scan.call_args_list])
        self.assertEqual((), self._state()[2])
        self.assertEqual("Read 1 changed OSV records, scanned 1 products.", self._get_task().message)

    def test_osv_delta_scan_continues_after_failed_product(self):
        self._put_state(self.t0)
        self._match_both_products()
        self.mock_scan.side_effect = [Exception("boom"), (0, 0, 0)]

        task_osv_delta_scan()

        self.assertEqual(2, self.mock_scan.call_count)
        self.mock_handle_task_exception.assert_called_once()
        self.assertEqual(Status.STATUS_FAILURE, self._get_task().status)
        self.assertEqual(self.t1, self._state()[0])


class TestTaskRetryUploadedFiles(BaseTestCase):
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.handle_task_exception")
    @patch("application.background_tasks.periodic_tasks.import_observations_tasks.retry_uploaded_files")
    def test_task_retry_uploaded_files_reports_and_reraises(self, mock_retry, mock_handle_task_exception):
        error = RuntimeError("boom")
        mock_retry.side_effect = error

        with self.assertRaises(RuntimeError):
            task_retry_uploaded_files.call_local()

        mock_handle_task_exception.assert_called_once_with(error)
