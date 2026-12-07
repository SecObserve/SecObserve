from datetime import timedelta
from io import BytesIO, StringIO
from unittest.mock import patch

from defusedcsv import csv
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient

from application.access_control.models import User
from application.core.models import (
    Branch,
    Observation,
    Product,
    Product_Member,
    Service,
)
from application.import_observations.models import Parser
from application.licenses.models import License_Component
from application.licenses.types import License_Policy_Evaluation_Result
from application.reports.models import Report
from unittests.base_test_case import BaseTestCase


class TestReportViewSet(BaseTestCase):
    def setUp(self):
        super().setUp()
        patcher = patch(
            "application.access_control.services.api_token_authentication.APITokenAuthentication.authenticate"
        )
        self.addCleanup(patcher.stop)
        self.mock_authenticate = patcher.start()

        self.user = User.objects.create(username="user_report@example.com")
        self.other_user = User.objects.create(username="other_report@example.com")
        self.mock_authenticate.return_value = self.user, None

        parser = Parser.objects.create(name="parser_report", type="SCA", source="File")
        self.product_a = Product.objects.create(name="product_a_report")
        self.product_b = Product.objects.create(name="product_b_report")
        Product_Member.objects.create(product=self.product_a, user=self.user, role=1)
        for product, title, severity in [
            (self.product_a, "a critical", "Critical"),
            (self.product_a, "a low", "Low"),
            (self.product_b, "b critical", "Critical"),
        ]:
            Observation.objects.create(
                product=product,
                parser=parser,
                title=title,
                current_severity=severity,
                parser_severity=severity,
                import_last_seen=timezone.now(),
            )

    def _create_report(self, user, **kwargs):
        values = {"name": "Critical observations", "entity": "observations", "format": "CSV"}
        values.update(kwargs)
        return Report.objects.create(user=user, **values)

    def _csv_rows(self, response):
        return list(csv.reader(StringIO(b"".join(response.streaming_content).decode("utf-8"), newline="")))

    def test_create(self):
        response = APIClient().post(
            "/api/reports/",
            {
                "name": "Critical",
                "entity": "observations",
                "query": "current_severity=Critical&ordering=-title",
                "columns": ["title", "product__name"],
                "format": "Excel",
            },
            format="json",
        )

        self.assertEqual(201, response.status_code, response.data)
        self.assertEqual(self.user, Report.objects.get(pk=response.data["id"]).user)
        self.assertNotIn("user", response.data)

    def test_create_unknown_column(self):
        response = APIClient().post(
            "/api/reports/",
            {"name": "x", "entity": "observations", "columns": ["identity_hash"]},
            format="json",
        )

        self.assertEqual(400, response.status_code)
        self.assertIn("Unknown columns: identity_hash", response.data["message"])

    def test_create_columns_not_a_list(self):
        response = APIClient().post(
            "/api/reports/",
            {"name": "x", "entity": "observations", "columns": "title"},
            format="json",
        )

        self.assertEqual(400, response.status_code)
        self.assertIn("Columns must be a list of strings", response.data["message"])

    def test_create_unknown_filter(self):
        response = APIClient().post(
            "/api/reports/",
            {"name": "x", "entity": "observations", "query": "severity=Critical"},
            format="json",
        )

        self.assertEqual(400, response.status_code)
        self.assertIn("Unknown filters: severity", response.data["message"])

    def test_create_invalid_filter_value(self):
        response = APIClient().post(
            "/api/reports/",
            {"name": "x", "entity": "observations", "query": "current_severity=Catastrophic"},
            format="json",
        )

        self.assertEqual(400, response.status_code)
        self.assertIn("Catastrophic", response.data["message"])

    def test_create_filter_with_product_without_permission(self):
        response = APIClient().post(
            "/api/reports/",
            {"name": "x", "entity": "observations", "query": f"product={self.product_b.pk}"},
            format="json",
        )
        self.assertEqual(400, response.status_code)
        self.assertIn("Select a valid choice", response.data["message"])

        response = APIClient().post(
            "/api/reports/",
            {"name": "x", "entity": "observations", "query": f"product={self.product_a.pk}"},
            format="json",
        )
        self.assertEqual(201, response.status_code, response.data)

    def test_create_filter_with_references_without_permission(self):
        product_group = Product.objects.create(name="product_group_report", is_product_group=True)
        self.product_b.product_group = product_group
        self.product_b.save()
        branch = Branch.objects.create(product=self.product_b, name="branch_report")
        service = Service.objects.create(product=self.product_b, name="service_report")

        for entity in ["observations", "license_components"]:
            for query in [
                f"product_group={product_group.pk}",
                f"branch={branch.pk}",
                f"origin_service={service.pk}",
            ]:
                with self.subTest(entity=entity, query=query):
                    response = APIClient().post(
                        "/api/reports/", {"name": "x", "entity": entity, "query": query}, format="json"
                    )

                    self.assertEqual(400, response.status_code)
                    self.assertIn("Select a valid choice", response.data["message"])

    def test_run_filter_with_product_without_permission(self):
        report = self._create_report(self.user, query=f"product={self.product_b.pk}")

        response = APIClient().get(f"/api/reports/{report.pk}/run/")

        self.assertEqual(400, response.status_code)

    def test_create_duplicate_name(self):
        self._create_report(self.user)

        response = APIClient().post(
            "/api/reports/", {"name": "Critical observations", "entity": "observations"}, format="json"
        )

        self.assertEqual(400, response.status_code)
        self.assertIn("Report with name Critical observations already exists", response.data["message"])

    def test_create_name_of_other_users_report(self):
        self._create_report(self.other_user)

        response = APIClient().post(
            "/api/reports/", {"name": "Critical observations", "entity": "observations"}, format="json"
        )

        self.assertEqual(201, response.status_code, response.data)

    def test_update_duplicate_name(self):
        self._create_report(self.user)
        report = self._create_report(self.user, name="Other")

        response = APIClient().patch(f"/api/reports/{report.pk}/", {"name": "Critical observations"}, format="json")

        self.assertEqual(400, response.status_code)
        self.assertIn("already exists", response.data["message"])

    def test_update_keeps_own_name(self):
        report = self._create_report(self.user)

        response = APIClient().patch(
            f"/api/reports/{report.pk}/", {"name": "Critical observations", "format": "Excel"}, format="json"
        )

        self.assertEqual(200, response.status_code, response.data)

    def test_update_validates_against_stored_entity(self):
        report = self._create_report(self.user, entity="license_components")

        response = APIClient().patch(f"/api/reports/{report.pk}/", {"columns": ["title"]}, format="json")

        self.assertEqual(400, response.status_code)

    def test_update_with_stored_query_that_became_invalid(self):
        report = self._create_report(self.user, query="current_severity=Catastrophic")

        response = APIClient().patch(f"/api/reports/{report.pk}/", {"name": "Renamed"}, format="json")

        self.assertEqual(200, response.status_code, response.data)
        report.refresh_from_db()
        self.assertEqual("Renamed", report.name)

    def test_update_keeps_entity_and_query(self):
        report = self._create_report(self.user, query="current_severity=Critical")

        response = APIClient().patch(
            f"/api/reports/{report.pk}/",
            {"entity": "license_components", "query": "component_name=x", "format": "Excel"},
            format="json",
        )

        self.assertEqual(200, response.status_code, response.data)
        report.refresh_from_db()
        self.assertEqual("observations", report.entity)
        self.assertEqual("current_severity=Critical", report.query)
        self.assertEqual("Excel", report.format)

    def test_list_filter_and_ordering(self):
        critical = self._create_report(self.user, name="Critical observations")
        licenses = self._create_report(self.user, name="Licenses", entity="license_components", format="Excel")
        all_observations = self._create_report(self.user, name="All observations", format="Excel")

        for query, expected in [
            ("name=OBSERVATIONS", [all_observations, critical]),
            ("entity=license_components", [licenses]),
            ("report_format=Excel", [all_observations, licenses]),
            ("ordering=-name", [licenses, critical, all_observations]),
            ("ordering=entity,name", [licenses, all_observations, critical]),
            ("ordering=format,name", [critical, all_observations, licenses]),
        ]:
            with self.subTest(query=query):
                response = APIClient().get(f"/api/reports/?{query}")

                self.assertEqual(200, response.status_code)
                self.assertEqual([report.pk for report in expected], [r["id"] for r in response.data["results"]])

    def test_run_csv_with_filters_columns_and_authorization(self):
        report = self._create_report(
            self.user, query="current_severity=Critical&ordering=title", columns=["title", "product__name"]
        )

        response = APIClient().get(f"/api/reports/{report.pk}/run/")

        self.assertEqual(200, response.status_code)
        self.assertEqual('attachment; filename="Critical_observations.csv"', response["Content-Disposition"])
        # The observation of product_b is critical too, but the user is no member of product_b
        self.assertEqual([["Title", "Product"], ["a critical", "product_a_report"]], self._csv_rows(response))

    def test_run_excel_all_columns(self):
        report = self._create_report(self.user, format="Excel", query="ordering=-title")

        response = APIClient().get(f"/api/reports/{report.pk}/run/")

        self.assertEqual(200, response.status_code)
        self.assertEqual('attachment; filename="Critical_observations.xlsx"', response["Content-Disposition"])
        rows = list(load_workbook(BytesIO(b"".join(response.streaming_content))).active.iter_rows(values_only=True))
        title = rows[0].index("Title")
        self.assertEqual(["a low", "a critical"], [row[title] for row in rows[1:]])

    def test_run_name_without_filename_characters(self):
        report = self._create_report(self.user, name="???")

        response = APIClient().get(f"/api/reports/{report.pk}/run/")

        self.assertEqual(200, response.status_code)
        self.assertEqual('attachment; filename="report.csv"', response["Content-Disposition"])

    def test_run_relative_dates(self):
        Observation.objects.filter(title="a low").update(
            created=timezone.now() - timedelta(days=40), import_last_seen=timezone.now() - timedelta(days=40)
        )

        for query, titles in [
            ("created_age=Past 30 days", ["a critical"]),
            ("created_age=Past 90 days", ["a critical", "a low"]),
            ("import_last_seen_age=Past 30 days", ["a critical"]),
            ("import_last_seen_age=Past 90 days", ["a critical", "a low"]),
        ]:
            with self.subTest(query=query):
                report = self._create_report(self.user, name=query, query=query + "&ordering=title", columns=["title"])

                response = APIClient().get(f"/api/reports/{report.pk}/run/")

                self.assertEqual(200, response.status_code)
                self.assertEqual([["Title"]] + [[title] for title in titles], self._csv_rows(response))

    def test_create_invalid_relative_date(self):
        response = APIClient().post(
            "/api/reports/",
            {"name": "x", "entity": "observations", "query": "created_age=Past 2 days"},
            format="json",
        )

        self.assertEqual(400, response.status_code)
        self.assertIn("Past 2 days", response.data["message"])

    def test_run_license_components(self):
        for name, result in [("allowed", "Allowed"), ("forbidden", "Forbidden")]:
            License_Component.objects.create(
                identity_hash=f"{name:_<64}",
                product=self.product_a,
                component_name=name,
                component_name_version=name,
                evaluation_result=result,
                numerical_evaluation_result=License_Policy_Evaluation_Result.NUMERICAL_RESULTS[result],
            )
        report = self._create_report(
            self.user,
            name="Forbidden",
            entity="license_components",
            query="evaluation_result=Forbidden",
            columns=["component_name_version", "evaluation_result"],
        )

        response = APIClient().get(f"/api/reports/{report.pk}/run/")

        self.assertEqual(200, response.status_code)
        self.assertEqual([["Component", "Evaluation result"], ["forbidden", "Forbidden"]], self._csv_rows(response))

    def test_columns(self):
        response = APIClient().get("/api/reports/columns/?entity=license_components")

        self.assertEqual(200, response.status_code)
        self.assertIn({"field": "component_name_version", "header": "Component"}, response.data)

    def test_columns_unknown_entity(self):
        response = APIClient().get("/api/reports/columns/?entity=products")

        self.assertEqual(400, response.status_code)
