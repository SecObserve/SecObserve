from datetime import datetime, timezone
from io import BytesIO
from types import SimpleNamespace
from unittest import TestCase

from django.test import SimpleTestCase, override_settings
from openpyxl import load_workbook

from application.commons.services.export import (
    ExportColumn,
    _escape_formula,
    excel_response,
    export_csv,
    export_excel,
    export_excel_columns,
)


class TestEscapeFormula(TestCase):
    def test_none_value(self):
        self.assertIsNone(_escape_formula(None))

    def test_non_string_value(self):
        self.assertEqual(_escape_formula(123), 123)
        self.assertEqual(_escape_formula(12.34), 12.34)
        self.assertEqual(_escape_formula([]), [])
        self.assertEqual(_escape_formula({}), {})

    def test_empty_string(self):
        self.assertEqual(_escape_formula(""), "")

    def test_normal_string(self):
        self.assertEqual(_escape_formula("Hello World"), "Hello World")

    def test_formula_injection_equals(self):
        self.assertEqual(_escape_formula("=SUM(A1:B2)"), "'=SUM(A1:B2)")

    def test_formula_injection_plus(self):
        self.assertEqual(_escape_formula("+SUM(A1:B2)"), "'+SUM(A1:B2)")

    def test_formula_injection_minus(self):
        self.assertEqual(_escape_formula("-SUM(A1:B2)"), "'-SUM(A1:B2)")

    def test_formula_injection_at(self):
        self.assertEqual(_escape_formula("@SUM(A1:B2)"), "'@SUM(A1:B2)")

    def test_formula_injection_tab(self):
        self.assertEqual(_escape_formula("\tSUM(A1:B2)"), "'\tSUM(A1:B2)")

    def test_formula_injection_carriage_return(self):
        self.assertEqual(_escape_formula("\rSUM(A1:B2)"), "'\rSUM(A1:B2)")

    def test_formula_not_at_start(self):
        self.assertEqual(_escape_formula("1=SUM(A1:B2)"), "1=SUM(A1:B2)")

    def test_special_characters_inside(self):
        self.assertEqual(_escape_formula("A=B+C"), "A=B+C")


class TestExportTimeZone(SimpleTestCase):
    @override_settings(TIME_ZONE="Asia/Ho_Chi_Minh")
    def test_csv_local_time(self):
        response = export_csv(
            [SimpleNamespace(created=datetime(2026, 10, 3, 20, 30, tzinfo=timezone.utc))], [], [], "test.csv"
        )

        self.assertEqual('attachment; filename="test.csv"', response["Content-Disposition"])
        self.assertEqual("text/csv", response["Content-Type"])
        self.assertEqual("Created\r\n2026-10-04 03:30:00+07:00\r\n", b"".join(response.streaming_content).decode())

    @override_settings(TIME_ZONE="Asia/Ho_Chi_Minh")
    def test_excel_local_time(self):
        workbook = export_excel(
            [SimpleNamespace(created=datetime(2026, 10, 3, 20, 30, tzinfo=timezone.utc))], "Test", [], []
        )

        response = excel_response(workbook, "test.xlsx")
        worksheet = load_workbook(BytesIO(b"".join(response.streaming_content))).active
        self.assertEqual([("Created",), (datetime(2026, 10, 4, 3, 30),)], list(worksheet.values))


class TestExportExcelStyle(TestCase):
    def test_excel_columns_style(self):
        workbook = export_excel_columns(
            [("some text", "https://example.com/#/observations/1/show", 1, None, datetime(2026, 12, 7, 8, 0))],
            "Test",
            [
                ExportColumn("Title", "title", 30),
                ExportColumn("URL", "url", 20),
                ExportColumn("ID", "id", 10),
                ExportColumn("Empty", "empty", 10),
                ExportColumn("Created", "created", 20),
            ],
        )

        response = excel_response(workbook, "test.xlsx")
        worksheet = load_workbook(BytesIO(b"".join(response.streaming_content))).active
        header, text, url, number = worksheet["A1"], worksheet["A2"], worksheet["B2"], worksheet["C2"]
        empty, created = worksheet["D2"], worksheet["E2"]
        self.assertTrue(header.font.bold)
        self.assertEqual(11, header.font.size)
        self.assertEqual("D9D9D9", header.fill.fgColor.rgb[-6:])
        self.assertTrue(header.alignment.wrap_text)
        self.assertEqual("top", text.alignment.vertical)
        self.assertTrue(text.alignment.wrap_text)
        self.assertEqual("top", url.alignment.vertical)
        self.assertFalse(url.alignment.wrap_text)
        # Fails if the date in E2 leaks its number format into the shared style
        self.assertEqual(1, number.value)
        self.assertEqual("top", number.alignment.vertical)
        self.assertFalse(number.alignment.wrap_text)
        self.assertIsNone(empty.value)
        self.assertIsNone(empty.alignment.vertical)
        self.assertEqual(datetime(2026, 12, 7, 8, 0), created.value)
        self.assertEqual("top", created.alignment.vertical)
        self.assertEqual(30, worksheet.column_dimensions["A"].width)
