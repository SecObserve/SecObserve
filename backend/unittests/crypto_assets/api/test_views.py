from io import BytesIO, StringIO
from unittest.mock import ANY, patch

from defusedcsv import csv
from openpyxl import load_workbook
from rest_framework.test import APIClient

from application.access_control.models import User
from application.core.models import Product, Product_Member
from application.crypto_assets.models import (
    Crypto_Asset,
    Crypto_Asset_Component_Relation,
)
from application.licenses.models import License_Component
from unittests.base_test_case import BaseTestCase


class _AuthenticatedTestCase(BaseTestCase):
    def setUp(self):
        super().setUp()
        patcher = patch(
            "application.access_control.services.api_token_authentication.APITokenAuthentication.authenticate"
        )
        self.addCleanup(patcher.stop)
        patcher.start().return_value = self.user, None


class TestCryptoAssetViewSetExport(_AuthenticatedTestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username="user_crypto_export@example.com")
        cls.product_a = Product.objects.create(name="product_a_crypto_export")
        product_b = Product.objects.create(name="product_b_crypto_export")
        Product_Member.objects.create(product=cls.product_a, user=cls.user, role=1)
        for product, name, asset_type in [
            (cls.product_a, "a algorithm", "algorithm"),
            (cls.product_a, "a certificate", "certificate"),
            (product_b, "b algorithm", "algorithm"),
        ]:
            Crypto_Asset.objects.create(identity_hash=f"{name:_<64}", product=product, name=name, asset_type=asset_type)

    def test_export_csv_with_filters_and_authorization(self):
        response = APIClient().get("/api/crypto_assets/export_csv/?asset_type=algorithm")

        self.assertEqual(200, response.status_code)
        rows = list(csv.reader(StringIO(b"".join(response.streaming_content).decode("utf-8"), newline="")))
        self.assertEqual(["a algorithm"], [row[rows[0].index("Name")] for row in rows[1:]])

    def test_export_excel_with_product_and_ordering(self):
        response = APIClient().get(f"/api/crypto_assets/export_excel/?product={self.product_a.pk}&ordering=-name")

        self.assertEqual(200, response.status_code)
        worksheet = load_workbook(BytesIO(b"".join(response.streaming_content)))["Crypto Assets"]
        rows = list(worksheet.iter_rows(values_only=True))
        self.assertEqual(["a certificate", "a algorithm"], [row[rows[0].index("Name")] for row in rows[1:]])


class TestCryptoAssetViewSetComponentRelations(_AuthenticatedTestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username="user_crypto_relations@example.com")
        product = Product.objects.create(name="product_crypto_relations")
        Product_Member.objects.create(product=product, user=cls.user, role=1)
        cls.certificate = Crypto_Asset.objects.create(identity_hash="c" * 64, product=product, name="certificate")
        cls.algorithm = Crypto_Asset.objects.create(identity_hash="a" * 64, product=product, name="algorithm")
        cls.certifi, cls.requests = [
            License_Component.objects.create(
                identity_hash=name[0] * 64,
                product=product,
                component_name=name,
                component_name_version=f"{name}:1.0",
                component_purl=f"pkg:pypi/{name}@1.0",
                numerical_evaluation_result=3,
            )
            for name in ["certifi", "requests"]
        ]
        for crypto_asset, license_component, relation_type in [
            (cls.certificate, cls.requests, "uses"),
            (cls.certificate, cls.certifi, "provides"),
            (cls.algorithm, cls.requests, "provides"),
        ]:
            Crypto_Asset_Component_Relation.objects.create(
                crypto_asset=crypto_asset, license_component=license_component, relation_type=relation_type
            )

    def _names(self, query: str) -> list[str]:
        response = APIClient().get(f"/api/crypto_assets/?ordering=name&{query}")
        self.assertEqual(200, response.status_code)
        return [result["name"] for result in response.data["results"]]

    def test_retrieve_component_relations(self):
        response = APIClient().get(f"/api/crypto_assets/{self.certificate.pk}/")

        self.assertEqual(200, response.status_code)
        self.assertEqual(
            [
                {
                    "id": ANY,
                    "license_component": self.certifi.pk,
                    "component_name_version": "certifi:1.0",
                    "component_purl": "pkg:pypi/certifi@1.0",
                    "relation_type": "provides",
                },
                {
                    "id": ANY,
                    "license_component": self.requests.pk,
                    "component_name_version": "requests:1.0",
                    "component_purl": "pkg:pypi/requests@1.0",
                    "relation_type": "uses",
                },
            ],
            response.data["component_relations"],
        )

    def test_list_has_no_component_relations(self):
        response = APIClient().get("/api/crypto_assets/")

        self.assertNotIn("component_relations", response.data["results"][0])

    def test_filter_component(self):
        self.assertEqual(["algorithm"], self._names("provided_by_component=requests"))
        self.assertEqual(["certificate"], self._names("used_by_component=requests"))
        self.assertEqual(["certificate"], self._names("provided_by_component=certifi"))
        # Name and relation type have to match the same relation: certifi provides the certificate, but doesn't use it
        self.assertEqual([], self._names("used_by_component=certifi"))
        self.assertEqual(["certificate"], self._names("provided_by_component=certifi&used_by_component=requests"))

    def test_filter_license_component(self):
        self.assertEqual(["algorithm"], self._names(f"provided_by_license_component={self.requests.pk}"))
        self.assertEqual(["certificate"], self._names(f"used_by_license_component={self.requests.pk}"))
        self.assertEqual([], self._names(f"used_by_license_component={self.certifi.pk}"))
