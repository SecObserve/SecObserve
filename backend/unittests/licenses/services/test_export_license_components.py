from datetime import datetime
from io import BytesIO, StringIO

from defusedcsv import csv
from django.core.management import call_command
from openpyxl import load_workbook
from rest_framework.exceptions import ValidationError

from application.commons.services.export import excel_response
from application.core.models import Product
from application.licenses.models import License, License_Component
from application.licenses.services.export_license_components import (
    COLUMNS,
    EXCLUDED_FIELDS,
    export_license_components_csv,
    export_license_components_csv_queryset,
    export_license_components_excel,
)
from unittests.base_test_case import BaseTestCase

HEADERS = [column.header for column in COLUMNS]


class TestLicenseGroupMemberSerializer(BaseTestCase):
    @classmethod
    def setUpClass(self):
        call_command(
            "loaddata",
            [
                "unittests/fixtures/initial_license_data.json",
                "unittests/fixtures/unittests_fixtures.json",
                "unittests/fixtures/unittests_license_fixtures.json",
            ],
        )

        super().setUpClass()

    def test_columns_cover_the_model(self):
        exported = {column.field.split("__")[0] for column in COLUMNS}
        annotations = {"license_component_url", "product_url"}
        fields = {field.name for field in License_Component._meta.concrete_fields}

        # A new field of License_Component has to be added to COLUMNS or EXCLUDED_FIELDS
        self.assertEqual(set(), fields - exported - set(EXCLUDED_FIELDS))
        self.assertEqual(set(), exported - fields - annotations)
        self.assertEqual(len(HEADERS), len(set(HEADERS)))

    def test_export_license_components_excel(self):
        product = Product.objects.get(pk=1)

        with self.assertNumQueries(2):
            response = excel_response(export_license_components_excel(product), "license_components.xlsx")
        worksheet = load_workbook(BytesIO(b"".join(response.streaming_content)))["License Components"]
        rows = [list(row) for row in worksheet.iter_rows(values_only=True)]

        self.assertEqual([HEADERS], rows[:1])
        self.assertEqual(2, len(rows))
        row = rows[1]
        self.assertEqual(1, row[HEADERS.index("ID")])
        self.assertTrue(row[HEADERS.index("License component URL")].endswith("#/license_components/1/show"))
        self.assertEqual("db_product_internal", row[HEADERS.index("Product")])
        self.assertEqual("internal_component:1.0.0", row[HEADERS.index("Component")])
        self.assertEqual("internal license", row[HEADERS.index("Imported declared license name")])
        self.assertEqual("Allowed", row[HEADERS.index("Evaluation result")])
        # The fixtures are in UTC, the export is in TIME_ZONE (CET)
        self.assertEqual(datetime(2022, 12, 15, 17, 10, 35, 513000), row[HEADERS.index("Created")])

    def test_export_license_components_csv(self):
        product = Product.objects.get(pk=1)
        License_Component.objects.filter(product=product).update(
            effective_spdx_license=License.objects.get(spdx_id="MIT")
        )

        with self.assertNumQueries(2):
            response = export_license_components_csv(product)

        self.assertEqual('attachment; filename="license_observations.csv"', response["Content-Disposition"])
        self.assertEqual("text/csv", response["Content-Type"])
        rows = list(csv.reader(StringIO(b"".join(response.streaming_content).decode("utf-8"), newline="")))
        self.assertEqual([HEADERS, rows[1]], rows)
        self.assertEqual("internal_component:1.0.0", rows[1][HEADERS.index("Component")])
        self.assertEqual("MIT", rows[1][HEADERS.index("Effective SPDX license")])

    def test_export_license_components_csv_columns(self):
        queryset = License_Component.objects.filter(product_id=1)

        response = export_license_components_csv_queryset(queryset, ["component_name_version", "id"])

        rows = list(csv.reader(StringIO(b"".join(response.streaming_content).decode("utf-8"), newline="")))
        self.assertEqual([["Component", "ID"], ["internal_component:1.0.0", "1"]], rows)

    def test_export_license_components_unknown_column(self):
        with self.assertRaises(ValidationError):
            export_license_components_csv_queryset(License_Component.objects.none(), ["identity_hash"])
