from dataclasses import dataclass
from os import path
from unittest.mock import ANY, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from drf_spectacular.generators import SchemaGenerator
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from application.access_control.models import User
from application.core.models import Branch, Product, Service
from application.import_observations.api.views import _get_or_create_branch, _scan
from application.import_observations.services.import_observations import (
    FileUploadParameters,
)
from unittests.base_test_case import BaseTestCase


@dataclass
class APITest:
    username: str
    url: str
    post_data: str
    expected_status_code: int
    expected_data: str


class TestImport(BaseTestCase):
    @classmethod
    @patch("application.core.signals.get_current_user")
    def setUpClass(self, mock_user):
        mock_user.return_value = None
        call_command(
            "loaddata",
            [
                "unittests/fixtures/initial_license_data.json",
                "unittests/fixtures/unittests_fixtures.json",
                "unittests/fixtures/unittests_license_fixtures.json",
            ],
        )
        super().setUpClass()

    @patch("application.access_control.services.api_token_authentication.APITokenAuthentication.authenticate")
    @patch("application.import_observations.api.views.file_upload_observations")
    def _test_api(self, data: APITest, mock_file_upload_observations, mock_authenticate):
        user = User.objects.get(username=data.username)
        mock_authenticate.return_value = user, None
        mock_file_upload_observations.return_value = 1, 2, 3, 4, 5, 6, 7, 8, 9

        with open(path.dirname(__file__) + "/test_views.py", "rb") as file:
            uploaded_file = SimpleUploadedFile("file.txt", file.read(), content_type="multipart/form-data")

            post_data = {
                "file": uploaded_file,
            }
            post_data.update(data.post_data)

            api_client = APIClient()
            response = api_client.post(data.url, post_data)

            self.assertEqual(response.status_code, data.expected_status_code)
            self.assertEqual(response.data, data.expected_data)

            if response.status_code != 200:
                mock_file_upload_observations.assert_not_called()
            else:
                if data.post_data.get("product"):
                    product = Product.objects.get(id=data.post_data.get("product"))
                else:
                    product = Product.objects.get(name=data.post_data.get("product_name"))
                if data.post_data.get("branch"):
                    branch = Branch.objects.get(id=data.post_data.get("branch"))
                else:
                    branch = Branch.objects.get(product=product.pk, name=data.post_data.get("branch_name"))
                service_name = ""
                if data.post_data.get("service_id"):
                    service_name = Service.objects.get(id=data.post_data.get("service_id")).name
                elif data.post_data.get("service"):
                    service_name = data.post_data.get("service")
                sbom = "sbom" in data.url
                mock_file_upload_observations.assert_called_once_with(
                    FileUploadParameters(
                        product=product,
                        branch=branch,
                        file=ANY,
                        service_name=service_name,
                        docker_image_name_tag=data.post_data.get("docker_image_name_tag", ""),
                        endpoint_url=data.post_data.get("endpoint_url", ""),
                        kubernetes_cluster=data.post_data.get("kubernetes_cluster", ""),
                        kubernetes_namespace=data.post_data.get("kubernetes_namespace", ""),
                        kubernetes_resource_type=data.post_data.get("kubernetes_resource_type", ""),
                        kubernetes_resource_name=data.post_data.get("kubernetes_resource_name", ""),
                        suppress_licenses=data.post_data.get("suppress_licenses", False),
                        sbom=sbom,
                    )
                )

    def test_file_upload_observations_by_id_no_product(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_observations_by_id/",
            post_data={},
            expected_status_code=400,
            expected_data={"message": "Product: This field is required."},
        )
        self._test_api(data)

    def test_file_upload_observations_by_id_product_not_found(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_observations_by_id/",
            post_data={
                "product": 99999,
            },
            expected_status_code=400,
            expected_data={"message": "Product 99999 does not exist"},
        )
        self._test_api(data)

    def test_file_upload_observations_by_id_no_permission(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_observations_by_id/",
            post_data={
                "product": 1,
            },
            expected_status_code=403,
            expected_data={"message": "You do not have permission to perform this action."},
        )
        self._test_api(data)

    def test_file_upload_observations_by_id_branch_not_found(self):
        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_observations_by_id/",
            post_data={
                "product": 1,
                "branch": 3,
            },
            expected_status_code=400,
            expected_data={"message": "Branch 3 does not exist for product db_product_internal"},
        )
        self._test_api(data)

    def test_file_upload_observations_by_id_service_not_found(self):
        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_observations_by_id/",
            post_data={
                "product": 1,
                "service_id": 3,
            },
            expected_status_code=400,
            expected_data={"message": "Service 3 does not exist for product db_product_internal"},
        )
        self._test_api(data)

    def test_file_upload_observations_by_id_service_name_successful(self):
        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_observations_by_id/",
            post_data={
                "product": 1,
                "branch": 1,
                "service": "service_name",
                "docker_image_name_tag": "docker_image_name_tag",
                "endpoint_url": "endpoint_url",
                "kubernetes_cluster": "kubernetes_cluster",
                "kubernetes_namespace": "kubernetes_namespace",
                "kubernetes_resource_type": "kubernetes_resource_type",
                "kubernetes_resource_name": "kubernetes_resource_name",
                "suppress_licenses": True,
            },
            expected_status_code=200,
            expected_data={
                "license_components_deleted": 6,
                "license_components_new": 4,
                "license_components_updated": 5,
                "observations_new": 1,
                "observations_resolved": 3,
                "observations_updated": 2,
            },
        )
        self._test_api(data)

    def test_file_upload_observations_by_id_service_id_successful(self):
        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_observations_by_id/",
            post_data={
                "product": 1,
                "branch": 1,
                "service_id": 1,
                "docker_image_name_tag": "docker_image_name_tag",
                "endpoint_url": "endpoint_url",
                "kubernetes_cluster": "kubernetes_cluster",
                "kubernetes_namespace": "kubernetes_namespace",
                "kubernetes_resource_type": "kubernetes_resource_type",
                "kubernetes_resource_name": "kubernetes_resource_name",
                "suppress_licenses": True,
            },
            expected_status_code=200,
            expected_data={
                "license_components_deleted": 6,
                "license_components_new": 4,
                "license_components_updated": 5,
                "observations_new": 1,
                "observations_resolved": 3,
                "observations_updated": 2,
            },
        )
        self._test_api(data)

    def test_file_upload_observations_by_name_no_product(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_observations_by_name/",
            post_data={},
            expected_status_code=400,
            expected_data={"message": "Product name: This field is required."},
        )
        self._test_api(data)

    def test_file_upload_observations_by_name_product_not_found(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_observations_by_name/",
            post_data={
                "product_name": "Unknown Product",
            },
            expected_status_code=400,
            expected_data={"message": "Product Unknown Product does not exist"},
        )
        self._test_api(data)

    def test_file_upload_observations_by_name_no_permission(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_observations_by_name/",
            post_data={
                "product_name": "db_product_internal",
            },
            expected_status_code=403,
            expected_data={"message": "You do not have permission to perform this action."},
        )
        self._test_api(data)

    def test_file_upload_observations_by_name_branch_not_found_default(self):
        product = Product.objects.get(name="db_product_internal")
        product.repository_default_branch = None
        product.save()

        for branch in Branch.objects.filter(product=product):
            branch.is_default_branch = False
            branch.save()

        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_observations_by_name/",
            post_data={
                "product_name": "db_product_internal",
                "branch_name": "Unknown Branch",
                "service": "service_name",
                "docker_image_name_tag": "docker_image_name_tag",
                "endpoint_url": "endpoint_url",
                "kubernetes_cluster": "kubernetes_cluster",
                "kubernetes_namespace": "kubernetes_namespace",
                "kubernetes_resource_type": "kubernetes_resource_type",
                "kubernetes_resource_name": "kubernetes_resource_name",
                "suppress_licenses": True,
            },
            expected_data={
                "license_components_deleted": 6,
                "license_components_new": 4,
                "license_components_updated": 5,
                "observations_new": 1,
                "observations_resolved": 3,
                "observations_updated": 2,
            },
            expected_status_code=200,
        )
        self._test_api(data)

        product = Product.objects.get(name="db_product_internal")
        branch = Branch.objects.get(product=product.pk, name="Unknown Branch")

        self.assertEqual(branch, product.repository_default_branch)
        self.assertTrue(branch.is_default_branch)

    def test_file_upload_observations_by_name_branch_not_found_no_default(self):
        product = Product.objects.get(name="db_product_internal")

        for branch in Branch.objects.filter(product=product):
            branch.is_default_branch = False
            branch.save()

        branch = Branch.objects.filter(product=product).first()
        if not branch:
            self.fail()
        branch.is_default_branch = True
        branch.save()

        product.repository_default_branch = branch
        product.save

        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_observations_by_name/",
            post_data={
                "product_name": "db_product_internal",
                "branch_name": "Unknown Branch",
                "service": "service_name",
                "docker_image_name_tag": "docker_image_name_tag",
                "endpoint_url": "endpoint_url",
                "kubernetes_cluster": "kubernetes_cluster",
                "kubernetes_namespace": "kubernetes_namespace",
                "kubernetes_resource_type": "kubernetes_resource_type",
                "kubernetes_resource_name": "kubernetes_resource_name",
                "suppress_licenses": True,
            },
            expected_data={
                "license_components_deleted": 6,
                "license_components_new": 4,
                "license_components_updated": 5,
                "observations_new": 1,
                "observations_resolved": 3,
                "observations_updated": 2,
            },
            expected_status_code=200,
        )
        self._test_api(data)

        product = Product.objects.get(name="db_product_internal")
        branch = Branch.objects.get(product=product.pk, name="Unknown Branch")

        self.assertNotEqual(branch, product.repository_default_branch)
        self.assertFalse(branch.is_default_branch)

    def test_file_upload_observations_by_name_successful(self):
        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_observations_by_name/",
            post_data={
                "product_name": "db_product_internal",
                "branch_name": "db_branch_internal_dev",
                "service": "service_name",
                "docker_image_name_tag": "docker_image_name_tag",
                "endpoint_url": "endpoint_url",
                "kubernetes_cluster": "kubernetes_cluster",
                "kubernetes_namespace": "kubernetes_namespace",
                "kubernetes_resource_type": "kubernetes_resource_type",
                "kubernetes_resource_name": "kubernetes_resource_name",
                "suppress_licenses": True,
            },
            expected_status_code=200,
            expected_data={
                "license_components_deleted": 6,
                "license_components_new": 4,
                "license_components_updated": 5,
                "observations_new": 1,
                "observations_resolved": 3,
                "observations_updated": 2,
            },
        )
        self._test_api(data)

    def test_file_upload_sbom_by_id_no_product(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_sbom_by_id/",
            post_data={},
            expected_status_code=400,
            expected_data={"message": "Product: This field is required."},
        )
        self._test_api(data)

    def test_file_upload_sbom_by_id_product_not_found(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_sbom_by_id/",
            post_data={
                "product": 99999,
            },
            expected_status_code=400,
            expected_data={"message": "Product 99999 does not exist"},
        )
        self._test_api(data)

    def test_file_upload_sbom_by_id_no_permission(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_sbom_by_id/",
            post_data={
                "product": 1,
            },
            expected_status_code=403,
            expected_data={"message": "You do not have permission to perform this action."},
        )
        self._test_api(data)

    def test_file_upload_sbom_by_id_branch_not_found(self):
        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_sbom_by_id/",
            post_data={
                "product": 1,
                "branch": 3,
            },
            expected_status_code=400,
            expected_data={"message": "Branch 3 does not exist for product db_product_internal"},
        )
        self._test_api(data)

    def test_file_upload_sbom_by_id_service_not_found(self):
        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_sbom_by_id/",
            post_data={
                "product": 1,
                "service_id": 3,
            },
            expected_status_code=400,
            expected_data={"message": "Service 3 does not exist for product db_product_internal"},
        )
        self._test_api(data)

    def test_file_upload_sbom_by_id_service_name_successful(self):
        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_sbom_by_id/",
            post_data={
                "product": 1,
                "branch": 1,
                "service": "service_name",
            },
            expected_status_code=200,
            expected_data={
                "license_components_deleted": 6,
                "license_components_new": 4,
                "license_components_updated": 5,
                "crypto_assets_new": 7,
                "crypto_assets_updated": 8,
                "crypto_assets_deleted": 9,
            },
        )
        self._test_api(data)

    def test_file_upload_sbom_by_id_service_id_successful(self):
        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_sbom_by_id/",
            post_data={"product": 1, "branch": 1, "service_id": 1},
            expected_status_code=200,
            expected_data={
                "license_components_deleted": 6,
                "license_components_new": 4,
                "license_components_updated": 5,
                "crypto_assets_new": 7,
                "crypto_assets_updated": 8,
                "crypto_assets_deleted": 9,
            },
        )
        self._test_api(data)

    def test_file_upload_sbom_by_name_no_product(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_sbom_by_name/",
            post_data={},
            expected_status_code=400,
            expected_data={"message": "Product name: This field is required."},
        )
        self._test_api(data)

    def test_file_upload_sbom_by_name_product_not_found(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_sbom_by_name/",
            post_data={
                "product_name": "Unknown Product",
            },
            expected_status_code=400,
            expected_data={"message": "Product Unknown Product does not exist"},
        )
        self._test_api(data)

    def test_file_upload_sbom_by_name_no_permission(self):
        data = APITest(
            username="db_internal_read",
            url="/api/import/file_upload_sbom_by_name/",
            post_data={
                "product_name": "db_product_internal",
            },
            expected_status_code=403,
            expected_data={"message": "You do not have permission to perform this action."},
        )
        self._test_api(data)

    def test_file_upload_sbom_by_name_branch_not_found_default(self):
        product = Product.objects.get(name="db_product_internal")
        product.repository_default_branch = None
        product.save()

        for branch in Branch.objects.filter(product=product):
            branch.is_default_branch = False
            branch.save()

        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_sbom_by_name/",
            post_data={
                "product_name": "db_product_internal",
                "branch_name": "Unknown Branch",
            },
            expected_data={
                "license_components_deleted": 6,
                "license_components_new": 4,
                "license_components_updated": 5,
                "crypto_assets_new": 7,
                "crypto_assets_updated": 8,
                "crypto_assets_deleted": 9,
            },
            expected_status_code=200,
        )
        self._test_api(data)

        product = Product.objects.get(name="db_product_internal")
        branch = Branch.objects.get(product=product.pk, name="Unknown Branch")

        self.assertEqual(branch, product.repository_default_branch)
        self.assertTrue(branch.is_default_branch)

    def test_file_upload_sbom_by_name_branch_not_found_no_default(self):
        product = Product.objects.get(name="db_product_internal")

        for branch in Branch.objects.filter(product=product):
            branch.is_default_branch = False
            branch.save()

        branch = Branch.objects.filter(product=product).first()
        if not branch:
            self.fail()
        branch.is_default_branch = True
        branch.save()

        product.repository_default_branch = branch
        product.save

        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_sbom_by_name/",
            post_data={
                "product_name": "db_product_internal",
                "branch_name": "Unknown Branch",
            },
            expected_data={
                "license_components_deleted": 6,
                "license_components_new": 4,
                "license_components_updated": 5,
                "crypto_assets_new": 7,
                "crypto_assets_updated": 8,
                "crypto_assets_deleted": 9,
            },
            expected_status_code=200,
        )
        self._test_api(data)

        product = Product.objects.get(name="db_product_internal")
        branch = Branch.objects.get(product=product.pk, name="Unknown Branch")

        self.assertNotEqual(branch, product.repository_default_branch)
        self.assertFalse(branch.is_default_branch)

    def test_file_upload_sbom_by_name_successful(self):
        data = APITest(
            username="db_internal_write",
            url="/api/import/file_upload_sbom_by_name/",
            post_data={
                "product_name": "db_product_internal",
                "branch_name": "db_branch_internal_dev",
            },
            expected_status_code=200,
            expected_data={
                "license_components_deleted": 6,
                "license_components_new": 4,
                "license_components_updated": 5,
                "crypto_assets_new": 7,
                "crypto_assets_updated": 8,
                "crypto_assets_deleted": 9,
            },
        )
        self._test_api(data)


class TestGetOrCreateBranch(BaseTestCase):
    def test_no_name(self):
        product = Product.objects.create(name="product_get_or_create_branch_none")

        self.assertIsNone(_get_or_create_branch(product, ""))

    def test_second_call_returns_same_branch(self):
        product = Product.objects.create(name="product_get_or_create_branch")

        branch = _get_or_create_branch(product, "feature/x")

        self.assertTrue(branch.is_default_branch)
        self.assertEqual(branch, _get_or_create_branch(product, "feature/x"))
        self.assertEqual(1, Branch.objects.filter(product=product).count())

    def test_existing_default_branch_keeps_new_branch_non_default(self):
        product = Product.objects.create(name="product_get_or_create_branch_default")
        Branch.objects.create(product=product, name="main", is_default_branch=True)
        product.refresh_from_db()

        branch = _get_or_create_branch(product, "feature/y")

        self.assertFalse(branch.is_default_branch)


class TestApiImportObservationsById(BaseTestCase):
    @patch("application.access_control.services.api_token_authentication.APITokenAuthentication.authenticate")
    def test_unknown_api_configuration(self, mock_authenticate):
        mock_authenticate.return_value = User(username="user", is_superuser=True), None

        response = APIClient().post(
            "/api/import/api_import_observations_by_id/", {"api_configuration": 99999}, format="json"
        )

        self.assertEqual(400, response.status_code)
        self.assertEqual("API Configuration 99999 does not exist", response.data["message"])


class TestScan(BaseTestCase):
    def setUp(self):
        super().setUp()
        self._patch("user_has_permission_or_403")
        self.mock_settings = self._patch("Settings")
        self.mock_osv = self._patch("OSVScanner")
        self.mock_vulnerablecode = self._patch("VulnerableCodeScanner")
        self.product = Product.objects.create(name="product_scan", osv_enabled=True, vulnerablecode_enabled=True)
        self.branch = Branch.objects.create(product=self.product, name="main")

    def _patch(self, name):
        # Not as class decorators, other test modules change patch.TEST_PREFIX globally
        patcher = patch(f"application.import_observations.api.views.{name}")
        self.addCleanup(patcher.stop)
        return patcher.start()

    def test_osv_product(self):
        self.mock_osv.return_value.scan_product.return_value = (1, 2, 3)

        response = _scan(self.product.pk, None, vulnerablecode=False)

        self.mock_osv.return_value.scan_product.assert_called_once_with(self.product, set_branch_last_import=True)
        self.mock_vulnerablecode.assert_not_called()
        self.assertEqual({"observations_new": 1, "observations_updated": 2, "observations_resolved": 3}, response.data)

    def test_vulnerablecode_branch(self):
        self.mock_settings.load.return_value.vulnerablecode_base_url = "http://vulnerablecode"
        self.mock_vulnerablecode.return_value.scan_branch.return_value = (4, 5, 6)

        response = _scan(self.product.pk, self.branch.pk, vulnerablecode=True)

        self.mock_vulnerablecode.return_value.scan_branch.assert_called_once_with(
            self.branch, set_branch_last_import=True
        )
        self.mock_osv.assert_not_called()
        self.assertEqual(4, response.data["observations_new"])

    def test_vulnerablecode_product_without_base_url(self):
        self.mock_settings.load.return_value.vulnerablecode_base_url = ""

        with self.assertRaisesMessage(ValidationError, "VulnerableCode base url is not set"):
            _scan(self.product.pk, None, vulnerablecode=True)
        self.mock_vulnerablecode.assert_not_called()

    def test_osv_not_enabled(self):
        Product.objects.filter(pk=self.product.pk).update(osv_enabled=False)

        with self.assertRaisesMessage(ValidationError, "OSV scan is not enabled for product product_scan"):
            _scan(self.product.pk, None, vulnerablecode=False)
        self.mock_osv.assert_not_called()

    def test_unknown_branch(self):
        response = _scan(self.product.pk, 99999, vulnerablecode=False)

        self.assertEqual(404, response.status_code)
        self.mock_osv.assert_not_called()


class TestScanOperationIds(BaseTestCase):
    def test_operation_ids_are_unique(self):
        schema = SchemaGenerator().get_schema(request=None, public=True)

        operation_ids = [
            operation["operationId"] for path_item in schema["paths"].values() for operation in path_item.values()
        ]
        self.assertEqual(len(operation_ids), len(set(operation_ids)))
