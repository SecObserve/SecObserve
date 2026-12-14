from io import BytesIO, StringIO
from unittest.mock import patch

from defusedcsv import csv
from openpyxl import load_workbook
from rest_framework.test import APIClient

from application.access_control.models import User
from application.core.models import Product, Product_Member
from application.crypto_assets.models import Crypto_Asset
from unittests.base_test_case import BaseTestCase


class TestCryptoAssetViewSetExport(BaseTestCase):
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

    def setUp(self):
        super().setUp()
        patcher = patch(
            "application.access_control.services.api_token_authentication.APITokenAuthentication.authenticate"
        )
        self.addCleanup(patcher.stop)
        patcher.start().return_value = self.user, None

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
