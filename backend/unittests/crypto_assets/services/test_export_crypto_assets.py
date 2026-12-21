from datetime import datetime
from io import BytesIO, StringIO

from defusedcsv import csv
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.exceptions import ValidationError

from application.commons.services.export import excel_response
from application.core.models import Product
from application.crypto_assets.models import (
    Crypto_Asset,
    Crypto_Asset_Component_Relation,
)
from application.crypto_assets.services.export_crypto_assets import (
    COLUMNS,
    EXCLUDED_FIELDS,
    export_crypto_assets_csv,
    export_crypto_assets_excel,
)
from application.licenses.models import License_Component
from unittests.base_test_case import BaseTestCase

HEADERS = [column.header for column in COLUMNS]


class TestExportCryptoAssets(BaseTestCase):
    @classmethod
    def setUpTestData(cls):
        product_group = Product.objects.create(name="group_crypto_export", is_product_group=True)
        product = Product.objects.create(name="product_crypto_export", product_group=product_group)
        cls.crypto_asset = Crypto_Asset.objects.create(
            identity_hash="a" * 64,
            product=product,
            name="RSA-4096 public key",
            asset_type="related-crypto-material",
            material_type="public-key",
            algorithm="RSA",
            key_size=4096,
            nist_quantum_security_level=0,
            crypto_properties='{"size": 4096}',
            not_valid_after=datetime(2030, 1, 1, 12, 0, tzinfo=timezone.UTC),
            locations="a.pem\nb.pem",
        )
        for name, relation_type in [
            ("certifi:1.0", "provides"),
            ("cryptography:2.0", "provides"),
            ("requests:3.0", "uses"),
        ]:
            license_component = License_Component.objects.create(
                identity_hash=name[0] * 64,
                product=product,
                component_name=name,
                component_name_version=name,
                numerical_evaluation_result=3,
            )
            Crypto_Asset_Component_Relation.objects.create(
                crypto_asset=cls.crypto_asset, license_component=license_component, relation_type=relation_type
            )
        cls.queryset = Crypto_Asset.objects.filter(product=product)

    def test_columns_cover_the_model(self):
        exported = {column.field.split("__")[0] for column in COLUMNS}
        annotations = {"crypto_asset_url", "product_url", "provided_by_components", "used_by_components"}
        fields = {field.name for field in Crypto_Asset._meta.concrete_fields}

        # A new field of Crypto_Asset has to be added to COLUMNS or EXCLUDED_FIELDS
        self.assertEqual(set(), fields - exported - set(EXCLUDED_FIELDS))
        self.assertEqual(set(), exported - fields - annotations)
        self.assertEqual(len(HEADERS), len(set(HEADERS)))

    def test_export_crypto_assets_excel(self):
        response = excel_response(export_crypto_assets_excel(self.queryset), "crypto_assets.xlsx")
        worksheet = load_workbook(BytesIO(b"".join(response.streaming_content)))["Crypto Assets"]
        rows = [list(row) for row in worksheet.iter_rows(values_only=True)]

        self.assertEqual([HEADERS], rows[:1])
        self.assertEqual(2, len(rows))
        row = rows[1]
        self.assertEqual(self.crypto_asset.pk, row[HEADERS.index("ID")])
        self.assertTrue(row[HEADERS.index("Crypto asset URL")].endswith(f"#/crypto_assets/{self.crypto_asset.pk}/show"))
        self.assertEqual("group_crypto_export", row[HEADERS.index("Product group")])
        self.assertEqual("product_crypto_export", row[HEADERS.index("Product")])
        self.assertEqual("RSA-4096 public key", row[HEADERS.index("Name")])
        self.assertEqual(4096, row[HEADERS.index("Key size")])
        self.assertEqual(0, row[HEADERS.index("NIST quantum security level")])
        # The export is in TIME_ZONE (CET)
        self.assertEqual(datetime(2030, 1, 1, 13, 0), row[HEADERS.index("Not valid after")])
        self.assertEqual("certifi:1.0, cryptography:2.0", row[HEADERS.index("Provided by components")])
        self.assertEqual("requests:3.0", row[HEADERS.index("Used by components")])

    def test_export_crypto_assets_csv(self):
        response = export_crypto_assets_csv(self.queryset)

        self.assertEqual('attachment; filename="crypto_assets.csv"', response["Content-Disposition"])
        self.assertEqual("text/csv", response["Content-Type"])
        rows = list(csv.reader(StringIO(b"".join(response.streaming_content).decode("utf-8"), newline="")))
        self.assertEqual([HEADERS, rows[1]], rows)
        self.assertEqual("RSA", rows[1][HEADERS.index("Algorithm")])
        self.assertEqual("a.pem NEWLINE b.pem", rows[1][HEADERS.index("Locations")])
        self.assertEqual("requests:3.0", rows[1][HEADERS.index("Used by components")])

    def test_export_crypto_assets_csv_columns(self):
        response = export_crypto_assets_csv(self.queryset, ["name", "key_size"])

        rows = list(csv.reader(StringIO(b"".join(response.streaming_content).decode("utf-8"), newline="")))
        self.assertEqual([["Name", "Key size"], ["RSA-4096 public key", "4096"]], rows)

    def test_export_crypto_assets_csv_relation_columns(self):
        response = export_crypto_assets_csv(self.queryset, ["provided_by_components", "name", "used_by_components"])

        rows = list(csv.reader(StringIO(b"".join(response.streaming_content).decode("utf-8"), newline="")))
        self.assertEqual(
            [
                ["Provided by components", "Name", "Used by components"],
                ["certifi:1.0, cryptography:2.0", "RSA-4096 public key", "requests:3.0"],
            ],
            rows,
        )

    def test_export_crypto_assets_unknown_column(self):
        with self.assertRaises(ValidationError):
            export_crypto_assets_csv(Crypto_Asset.objects.none(), ["identity_hash"])
