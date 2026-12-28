from typing import Any, Optional
from unittest.mock import call, patch

from django.core.management import call_command
from django.utils import timezone

from application.commons.models import Settings
from application.core.models import Branch, Observation, Product, Service
from application.core.types import Status
from application.import_observations.models import Parser, Vulnerability_Check
from application.import_observations.parsers.base_parser import BaseParser
from application.import_observations.scanners.base_scanner import (
    BaseScanner,
    ScanException,
)
from application.import_observations.services.import_observations import (
    ImportParameters,
)
from application.import_observations.types import Parser_Type
from application.licenses.models import License_Component
from unittests.base_test_case import BaseTestCase

PARSER_NAME = "Scanner Stub"


class ParserStub(BaseParser):
    @classmethod
    def get_name(cls) -> str:
        return PARSER_NAME

    @classmethod
    def get_type(cls) -> str:
        return Parser_Type.TYPE_SCA

    def get_observations(self, data: Any, product: Product, branch: Optional[Branch]) -> tuple[list[Observation], str]:
        return [], PARSER_NAME


class ScannerStub(BaseScanner):
    def __init__(self) -> None:
        super().__init__()
        self.parser = ParserStub()

    def _do_scan(self, license_components: list[License_Component], product, branch) -> Any:
        return "scan_result"


class TestBaseScanner(BaseTestCase):
    @classmethod
    def setUpTestData(cls):
        call_command(
            "loaddata",
            [
                "unittests/fixtures/initial_license_data.json",
                "unittests/fixtures/unittests_fixtures.json",
                "unittests/fixtures/unittests_license_fixtures.json",
            ],
            verbosity=0,
        )
        Parser.objects.create(name=PARSER_NAME, type="SCA", source="Other")
        # The settings have to exist in the database, otherwise every Settings.load() returns a new
        # unsaved instance, and unsaved model instances are never equal to each other
        Settings.load().save()

        license_component = License_Component.objects.get(product_id=1)
        license_component.component_purl = "pkg:pypi/django@5.1.8"
        license_component.component_purl_type = "pypi"
        license_component.save()

    def setUp(self):
        self.product = Product.objects.get(id=1)
        self.license_component = License_Component.objects.get(product=self.product)

        self.branch_main = Branch.objects.get(product=self.product, name="db_branch_internal_main")
        self.branch_dev = Branch.objects.get(product=self.product, name="db_branch_internal_dev")

        self.service_frontend = Service.objects.get(product=self.product, name="db_service_internal_frontend")
        self.service_backend = Service.objects.get(product=self.product, name="db_service_internal_backend")

    # ---------------------------------------------------------------
    # scan_product
    # ---------------------------------------------------------------

    @patch("application.import_observations.scanners.base_scanner.BaseScanner._scan_license_components")
    def test_scan_product_no_branch_no_service(
        self,
        mock_scan_license_components,
    ):
        self.license_component.branch = None
        self.license_component.origin_service = None
        self.license_component.save()

        mock_scan_license_components.return_value = (0, 0, 0)
        ScannerStub().scan_product(self.product, set_branch_last_import=False)

        expected_calls = [
            call([self.license_component], self.product, None, None),
            call([], self.product, self.branch_dev, None, False),
            call([], self.product, self.branch_main, None, False),
            call([], self.product, None, self.service_backend),
            call([], self.product, self.branch_dev, self.service_backend, False),
            call([], self.product, self.branch_main, self.service_backend, False),
            call([], self.product, None, self.service_frontend),
            call([], self.product, self.branch_dev, self.service_frontend, False),
            call([], self.product, self.branch_main, self.service_frontend, False),
        ]
        mock_scan_license_components.assert_has_calls(expected_calls)

    @patch("application.import_observations.scanners.base_scanner.BaseScanner._scan_license_components")
    def test_scan_product_branch_no_service(
        self,
        mock_scan_license_components,
    ):
        self.license_component.branch = self.branch_dev
        self.license_component.origin_service = None
        self.license_component.save()

        mock_scan_license_components.return_value = (0, 0, 0)
        ScannerStub().scan_product(self.product, set_branch_last_import=False)

        expected_calls = [
            call([], self.product, None, None),
            call([self.license_component], self.product, self.branch_dev, None, False),
            call([], self.product, self.branch_main, None, False),
            call([], self.product, None, self.service_backend),
            call([], self.product, self.branch_dev, self.service_backend, False),
            call([], self.product, self.branch_main, self.service_backend, False),
            call([], self.product, None, self.service_frontend),
            call([], self.product, self.branch_dev, self.service_frontend, False),
            call([], self.product, self.branch_main, self.service_frontend, False),
        ]
        mock_scan_license_components.assert_has_calls(expected_calls)

    @patch("application.import_observations.scanners.base_scanner.BaseScanner._scan_license_components")
    def test_scan_product_no_branch_but_service(
        self,
        mock_scan_license_components,
    ):
        self.license_component.branch = None
        self.license_component.origin_service = self.service_frontend
        self.license_component.save()

        mock_scan_license_components.return_value = (0, 0, 0)
        ScannerStub().scan_product(self.product, set_branch_last_import=False)

        expected_calls = [
            call([], self.product, None, None),
            call([], self.product, self.branch_dev, None, False),
            call([], self.product, self.branch_main, None, False),
            call([], self.product, None, self.service_backend),
            call([], self.product, self.branch_dev, self.service_backend, False),
            call([], self.product, self.branch_main, self.service_backend, False),
            call([self.license_component], self.product, None, self.service_frontend),
            call([], self.product, self.branch_dev, self.service_frontend, False),
            call([], self.product, self.branch_main, self.service_frontend, False),
        ]
        mock_scan_license_components.assert_has_calls(expected_calls)

    @patch("application.import_observations.scanners.base_scanner.BaseScanner._scan_license_components")
    def test_scan_product_branch_and_service(
        self,
        mock_scan_license_components,
    ):
        self.license_component.branch = self.branch_main
        self.license_component.origin_service = self.service_frontend
        self.license_component.save()

        mock_scan_license_components.return_value = (0, 0, 0)
        ScannerStub().scan_product(self.product, set_branch_last_import=True)

        expected_calls = [
            call([], self.product, None, None),
            call([], self.product, self.branch_dev, None, True),
            call([], self.product, self.branch_main, None, True),
            call([], self.product, None, self.service_backend),
            call([], self.product, self.branch_dev, self.service_backend, True),
            call([], self.product, self.branch_main, self.service_backend, True),
            call([], self.product, None, self.service_frontend),
            call([], self.product, self.branch_dev, self.service_frontend, True),
            call([self.license_component], self.product, self.branch_main, self.service_frontend, True),
        ]
        mock_scan_license_components.assert_has_calls(expected_calls)

    @patch("application.import_observations.scanners.base_scanner.BaseScanner._scan_license_components")
    def test_scan_product_sums_numbers(self, mock_scan_license_components):
        mock_scan_license_components.return_value = (1, 2, 3)

        numbers = ScannerStub().scan_product(self.product, set_branch_last_import=False)

        # 1 product + 2 branches + 2 services + 2 services * 2 branches = 9 calls
        self.assertEqual(9, mock_scan_license_components.call_count)
        self.assertEqual((9, 18, 27), numbers)

    # ---------------------------------------------------------------
    # scan_branch
    # ---------------------------------------------------------------

    @patch("application.import_observations.scanners.base_scanner.BaseScanner._scan_license_components")
    def test_scan_branch(
        self,
        mock_scan_license_components,
    ):
        self.license_component.branch = self.branch_main
        self.license_component.origin_service = self.service_frontend
        self.license_component.save()

        mock_scan_license_components.return_value = (0, 0, 0)
        ScannerStub().scan_branch(self.branch_main, set_branch_last_import=True)

        expected_calls = [
            call([], self.product, self.branch_main, None, True),
            call([], self.product, self.branch_main, self.service_backend, True),
            call([self.license_component], self.product, self.branch_main, self.service_frontend, True),
        ]
        mock_scan_license_components.assert_has_calls(expected_calls)

    @patch("application.import_observations.scanners.base_scanner.BaseScanner._scan_license_components")
    def test_scan_branch_sums_numbers(self, mock_scan_license_components):
        mock_scan_license_components.return_value = (1, 2, 3)

        numbers = ScannerStub().scan_branch(self.branch_main, set_branch_last_import=False)

        # 1 branch without service + 2 services = 3 calls
        self.assertEqual(3, mock_scan_license_components.call_count)
        self.assertEqual((3, 6, 9), numbers)

    # ---------------------------------------------------------------
    # _scan_license_components
    # ---------------------------------------------------------------

    @patch("application.import_observations.scanners.base_scanner._process_data")
    def test_scan_license_components_no_license_components(self, mock_process_data):
        numbers = ScannerStub()._scan_license_components([], self.product, None, None)

        self.assertEqual((0, 0, 0), numbers)
        mock_process_data.assert_not_called()

    @patch("application.import_observations.scanners.base_scanner._process_data")
    def test_scan_license_components_no_parser(self, mock_process_data):
        scanner = ScannerStub()
        scanner.parser = None

        with self.assertRaises(ScanException) as e:
            scanner._scan_license_components([], self.product, None, None)

        self.assertEqual("No parser set in scanner class", str(e.exception))
        mock_process_data.assert_not_called()

    @patch("application.import_observations.scanners.base_scanner._process_data")
    def test_scan_license_components_parser_not_found(self, mock_process_data):
        Parser.objects.filter(name=PARSER_NAME).delete()

        with self.assertRaises(ScanException) as e:
            ScannerStub()._scan_license_components([self.license_component], self.product, None, None)

        self.assertEqual(f"Parser {PARSER_NAME} not found", str(e.exception))
        mock_process_data.assert_not_called()

    @patch("application.import_observations.services.import_observations.emit_import_event")
    def test_scan_license_components_emits_import_completed_once(self, mock_emit_import):
        numbers = ScannerStub()._scan_license_components(
            [self.license_component], self.product, self.branch_main, self.service_frontend
        )

        mock_emit_import.assert_called_once()
        kwargs = mock_emit_import.call_args.kwargs
        self.assertEqual(self.product, kwargs["product"])
        self.assertEqual(PARSER_NAME, kwargs["parser_name"])
        self.assertEqual(numbers, kwargs["numbers"])

    @patch("application.import_observations.services.import_observations.emit_import_event")
    def test_scan_license_components_does_not_set_branch_last_import(self, mock_emit_import):
        self.branch_main.last_import = None
        self.branch_main.save()

        ScannerStub()._scan_license_components(
            [self.license_component], self.product, self.branch_main, self.service_frontend, False
        )

        self.branch_main.refresh_from_db()
        self.assertIsNone(self.branch_main.last_import)

    @patch("application.import_observations.services.import_observations.emit_import_event")
    def test_scan_license_components_sets_branch_last_import(self, mock_emit_import):
        self.branch_main.last_import = None
        self.branch_main.save()

        ScannerStub()._scan_license_components(
            [self.license_component], self.product, self.branch_main, self.service_frontend, True
        )

        self.branch_main.refresh_from_db()
        self.assertIsNotNone(self.branch_main.last_import)

    @patch("application.import_observations.scanners.base_scanner._process_data")
    def test_scan_license_components_success(self, mock_process_data):
        mock_process_data.return_value = (1, 2, 3)

        numbers = ScannerStub()._scan_license_components(
            [self.license_component], self.product, self.branch_main, self.service_frontend
        )

        self.assertEqual((1, 2, 3), numbers)

        mock_process_data.assert_called_once_with(
            ImportParameters(
                product=self.product,
                branch=self.branch_main,
                service=self.service_frontend,
                parser=Parser.objects.get(name=PARSER_NAME),
                filename="",
                api_configuration_name="",
                docker_image_name_tag="",
                endpoint_url="",
                kubernetes_cluster="",
                kubernetes_namespace="",
                kubernetes_resource_type="",
                kubernetes_resource_name="",
                imported_observations=[],
            ),
            Settings.load(),
        )

        vulnerability_check = Vulnerability_Check.objects.get(
            product=self.product,
            branch=self.branch_main,
            service=self.service_frontend,
            filename="",
            api_configuration_name="",
        )
        self.assertEqual(1, vulnerability_check.last_import_observations_new)
        self.assertEqual(2, vulnerability_check.last_import_observations_updated)
        self.assertEqual(3, vulnerability_check.last_import_observations_resolved)
        self.assertEqual(PARSER_NAME, vulnerability_check.scanner)

    def test_scan_license_components_only_resolves_own_observations(self):
        parsers = [
            Parser.objects.get(name=PARSER_NAME),
            Parser.objects.create(name="Other Scanner Stub", type="SCA", source="Other"),
            Parser.objects.create(name="Manual Stub", type="Manual", source="Manual"),
        ]
        for service in (self.service_frontend, None):
            with self.subTest(service=service):
                observations = [
                    Observation.objects.create(
                        product=self.product,
                        branch=self.branch_main,
                        origin_service=service,
                        parser=parser,
                        title="CVE-2026-1",
                        parser_status=Status.STATUS_OPEN,
                        import_last_seen=timezone.now(),
                    )
                    for parser in parsers
                ]

                numbers = ScannerStub()._scan_license_components(
                    [self.license_component], self.product, self.branch_main, service
                )

                self.assertEqual((0, 0, 1), numbers)
                for observation in observations:
                    observation.refresh_from_db()
                self.assertEqual(
                    [Status.STATUS_RESOLVED, Status.STATUS_OPEN, Status.STATUS_OPEN],
                    [observation.current_status for observation in observations],
                )

    def test_scan_license_components_finding_like_manual_observation(self):
        manual_observation = Observation.objects.create(
            product=self.product,
            branch=self.branch_main,
            parser=Parser.objects.create(name="Manual Stub", type="Manual", source="Manual"),
            title="CVE-2026-1",
            description="manual",
            parser_status=Status.STATUS_OPEN,
            import_last_seen=timezone.now(),
        )

        for expected_numbers in ((1, 0, 0), (0, 1, 0)):
            with patch.object(
                ParserStub, "get_observations", return_value=([Observation(title="CVE-2026-1")], PARSER_NAME)
            ):
                numbers = ScannerStub()._scan_license_components(
                    [self.license_component], self.product, self.branch_main, None
                )
            self.assertEqual(expected_numbers, numbers)

        manual_observation.refresh_from_db()
        self.assertEqual(Status.STATUS_OPEN, manual_observation.current_status)
        self.assertEqual("manual", manual_observation.description)

    @patch("application.import_observations.scanners.base_scanner._process_data")
    @patch.object(ScannerStub, "_do_scan", return_value="scan_result")
    def test_scan_license_components_internal_components(self, mock_do_scan, mock_process_data):
        mock_process_data.return_value = (0, 0, 0)
        settings = Settings.load()
        settings.internal_components = "pkg:npm/%40myscope/\n\n  pkg:MAVEN/com\\.mycompany\\.  \n"
        settings.save()

        internal_npm = License_Component(component_purl="pkg:npm/%40myscope/lib@1.0.0")
        internal_maven = License_Component(component_purl="pkg:maven/com.mycompany.app/core@2.0")
        external_npm = License_Component(component_purl="pkg:npm/lodash@4.17.21")
        # Not at the start of the purl, re.match doesn't find it
        external_maven = License_Component(component_purl="pkg:maven/org.other/pkg:npm/%40myscope/x@1")

        ScannerStub()._scan_license_components(
            [internal_npm, external_npm, internal_maven, external_maven], self.product, None, None
        )

        mock_do_scan.assert_called_once_with([external_npm, external_maven], self.product, None)

    @patch("application.import_observations.scanners.base_scanner._process_data")
    @patch.object(ScannerStub, "_do_scan", return_value="scan_result")
    def test_scan_license_components_only_internal_components(self, mock_do_scan, mock_process_data):
        mock_process_data.return_value = (0, 0, 2)
        settings = Settings.load()
        settings.internal_components = "pkg:npm/%40myscope/"
        settings.save()

        numbers = ScannerStub()._scan_license_components(
            [License_Component(component_purl="pkg:npm/%40myscope/lib@1.0.0")], self.product, None, None
        )

        # The empty scan is processed, so that observations of earlier scans are resolved
        mock_do_scan.assert_called_once_with([], self.product, None)
        mock_process_data.assert_called_once()
        self.assertEqual((0, 0, 2), numbers)

    # ---------------------------------------------------------------
    # _do_scan
    # ---------------------------------------------------------------

    def test_do_scan_not_implemented(self):
        with self.assertRaises(NotImplementedError) as e:
            BaseScanner()._do_scan([], None, None)

        self.assertEqual("scan_license_components() must be overridden", str(e.exception))
