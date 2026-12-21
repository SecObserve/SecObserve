from datetime import timedelta
from io import BytesIO, StringIO
from unittest.mock import patch

from defusedcsv import csv
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient

from application.access_control.models import (
    Authorization_Group,
    Authorization_Group_Member,
    User,
)
from application.core.models import (
    Branch,
    Observation,
    Product,
    Product_Authorization_Group_Member,
    Product_Member,
    Service,
)
from application.crypto_assets.models import Crypto_Asset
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

    def test_run_crypto_assets(self):
        for product, name, asset_type in [
            (self.product_a, "a algorithm", "algorithm"),
            (self.product_a, "a certificate", "certificate"),
            (self.product_b, "b algorithm", "algorithm"),
        ]:
            Crypto_Asset.objects.create(identity_hash=f"{name:_<64}", product=product, name=name, asset_type=asset_type)
        report = self._create_report(
            self.user,
            name="Algorithms",
            entity="crypto_assets",
            query="asset_type=algorithm&ordering=name",
            columns=["name", "asset_type"],
        )

        response = APIClient().get(f"/api/reports/{report.pk}/run/")

        self.assertEqual(200, response.status_code)
        self.assertEqual([["Name", "Asset type"], ["a algorithm", "algorithm"]], self._csv_rows(response))

    def test_columns_crypto_assets(self):
        response = APIClient().get("/api/reports/columns/?entity=crypto_assets")

        self.assertEqual(200, response.status_code)
        self.assertIn({"field": "nist_quantum_security_level", "header": "NIST quantum security level"}, response.data)

    def test_columns(self):
        response = APIClient().get("/api/reports/columns/?entity=license_components")

        self.assertEqual(200, response.status_code)
        self.assertIn({"field": "component_name_version", "header": "Component"}, response.data)

    def test_columns_unknown_entity(self):
        response = APIClient().get("/api/reports/columns/?entity=products")

        self.assertEqual(400, response.status_code)

    def _share_users(self, query=""):
        response = APIClient().get("/api/reports/share_users/", {"query": query})
        self.assertEqual(200, response.status_code, response.data)
        return {user["username"] for user in response.data}

    def test_share_users_without_product(self):
        users = self._share_users("current_severity=Critical")

        self.assertIn("other_report@example.com", users)
        self.assertNotIn("user_report@example.com", users)

    def test_share_users_with_product(self):
        member = User.objects.create(username="member_report@example.com")
        Product_Member.objects.create(product=self.product_a, user=member, role=1)
        upload = User.objects.create(username="upload_report@example.com")
        Product_Member.objects.create(product=self.product_a, user=upload, role=2)
        reader = User.objects.create(username="reader_report@example.com", instance_role=1)
        superuser = User.objects.create(username="superuser_report@example.com", is_superuser=True)
        group_member = User.objects.create(username="group_member_report@example.com")
        authorization_group = self._authorization_group("group_user_report", self.product_a, member=False)
        Authorization_Group_Member.objects.create(authorization_group=authorization_group, user=group_member)

        users = self._share_users(f"product={self.product_a.pk}")

        self.assertTrue({member.username, reader.username, superuser.username, group_member.username} <= users)
        self.assertFalse({upload.username, self.other_user.username, self.user.username} & users)

    def test_share_users_with_product_group(self):
        product_group = Product.objects.create(name="product_group_share_report", is_product_group=True)
        Product_Member.objects.create(product=product_group, user=self.user, role=1)
        self.product_a.product_group = product_group
        self.product_a.save()
        group_member = User.objects.create(username="group_member_report@example.com")
        Product_Member.objects.create(product=product_group, user=group_member, role=1)
        product_member = User.objects.create(username="product_member_report@example.com")
        Product_Member.objects.create(product=self.product_a, user=product_member, role=1)

        users = self._share_users(f"product_group={product_group.pk}")

        self.assertIn(group_member.username, users)
        # Members of a product of the group may not see the group
        self.assertNotIn(product_member.username, users)

    def test_share_users_with_product_without_permission(self):
        response = APIClient().get("/api/reports/share_users/", {"query": f"product={self.product_b.pk}"})

        self.assertEqual(400, response.status_code)

    def test_create_shared_with_permission(self):
        member = User.objects.create(username="member_report@example.com")
        Product_Member.objects.create(product=self.product_a, user=member, role=1)

        response = APIClient().post(
            "/api/reports/",
            {
                "name": "x",
                "entity": "observations",
                "query": f"product={self.product_a.pk}",
                # The owner is dropped
                "shared_with": [member.pk, self.user.pk],
            },
            format="json",
        )

        self.assertEqual(201, response.status_code, response.data)
        self.assertEqual([member.pk], response.data["shared_with"])
        self.assertIsNone(response.data["shared_by"])

    def test_create_shared_without_permission(self):
        response = APIClient().post(
            "/api/reports/",
            {
                "name": "x",
                "entity": "observations",
                "query": f"product={self.product_a.pk}",
                "shared_with": [self.other_user.pk],
            },
            format="json",
        )

        self.assertEqual(400, response.status_code)
        self.assertIn(str(self.other_user.pk), response.data["message"])
        self.assertNotIn("other_report@example.com", response.data["message"])

    def test_update_shared_without_permission(self):
        report = self._create_report(self.user, query=f"product={self.product_a.pk}")

        response = APIClient().patch(f"/api/reports/{report.pk}/", {"shared_with": [self.other_user.pk]}, format="json")

        self.assertEqual(400, response.status_code)
        self.assertEqual([], list(report.shared_with.all()))

    def test_update_shared_lost_permission(self):
        report = self._create_report(self.user, query=f"product={self.product_a.pk}")
        report.shared_with.add(self.other_user)

        # other_user has no permission for product_a, the existing share must not block editing
        response = APIClient().patch(
            f"/api/reports/{report.pk}/", {"name": "Renamed", "shared_with": [self.other_user.pk]}, format="json"
        )

        self.assertEqual(200, response.status_code, response.data)
        self.assertEqual([self.other_user.pk], response.data["shared_with"])

    def test_shared_report_for_recipient(self):
        report = self._create_report(self.other_user, columns=["title"], query="ordering=title")
        report.shared_with.add(self.user)
        self._create_report(self.other_user, name="Not shared")

        response = APIClient().get("/api/reports/")
        self.assertEqual(200, response.status_code)
        self.assertEqual([report.pk], [r["id"] for r in response.data["results"]])
        self.assertEqual("other_report@example.com", response.data["results"][0]["shared_by"])
        # Recipients must not see with whom else the report is shared
        self.assertEqual([], response.data["results"][0]["shared_with"])
        self.assertEqual([], response.data["results"][0]["shared_with_authorization_groups"])
        self.assertEqual([], response.data["results"][0]["shared_with_data"])
        self.assertEqual([], response.data["results"][0]["shared_with_authorization_groups_data"])

        # Runs with the permissions of the recipient
        response = APIClient().get(f"/api/reports/{report.pk}/run/")
        self.assertEqual(200, response.status_code)
        self.assertEqual([["Title"], ["a critical"], ["a low"]], self._csv_rows(response))

        response = APIClient().patch(f"/api/reports/{report.pk}/", {"name": "Renamed"}, format="json")
        self.assertEqual(404, response.status_code)
        response = APIClient().delete(f"/api/reports/{report.pk}/")
        self.assertEqual(404, response.status_code)
        self.assertTrue(Report.objects.filter(pk=report.pk).exists())

    def test_create_name_of_shared_report(self):
        report = self._create_report(self.other_user)
        report.shared_with.add(self.user)

        response = APIClient().post(
            "/api/reports/", {"name": "Critical observations", "entity": "observations"}, format="json"
        )

        self.assertEqual(201, response.status_code, response.data)

    def _authorization_group(self, name, product=None, role=1, member=True):
        authorization_group = Authorization_Group.objects.create(name=name)
        if member:
            Authorization_Group_Member.objects.create(authorization_group=authorization_group, user=self.user)
        if product:
            Product_Authorization_Group_Member.objects.create(
                product=product, authorization_group=authorization_group, role=role
            )
        return authorization_group

    def _share_authorization_groups(self, query=""):
        response = APIClient().get("/api/reports/share_authorization_groups/", {"query": query})
        self.assertEqual(200, response.status_code, response.data)
        return {authorization_group["name"] for authorization_group in response.data}

    def test_share_authorization_groups_without_product(self):
        self._authorization_group("group_own_report")
        self._authorization_group("group_foreign_report", member=False)

        self.assertEqual({"group_own_report"}, self._share_authorization_groups("current_severity=Critical"))

    def test_share_authorization_groups_with_product(self):
        product_group = Product.objects.create(name="product_group_group_report", is_product_group=True)
        self.product_a.product_group = product_group
        self.product_a.save()
        self._authorization_group("group_reader_report", self.product_a)
        self._authorization_group("group_product_group_report", product_group)
        self._authorization_group("group_upload_report", self.product_a, role=2)
        self._authorization_group("group_other_product_report", self.product_b)
        self._authorization_group("group_no_role_report")
        self._authorization_group("group_foreign_report", self.product_a, member=False)

        self.assertEqual(
            {"group_reader_report", "group_product_group_report"},
            self._share_authorization_groups(f"product={self.product_a.pk}"),
        )
        # Roles for a product of the group don't count for the group
        Product_Member.objects.create(product=product_group, user=self.user, role=1)
        self.assertEqual(
            {"group_product_group_report"}, self._share_authorization_groups(f"product_group={product_group.pk}")
        )

    def test_create_shared_with_authorization_group(self):
        allowed = self._authorization_group("group_allowed_report", self.product_a)
        not_allowed = self._authorization_group("group_not_allowed_report")
        values = {"name": "x", "entity": "observations", "query": f"product={self.product_a.pk}"}

        response = APIClient().post(
            "/api/reports/", values | {"shared_with_authorization_groups": [not_allowed.pk]}, format="json"
        )
        self.assertEqual(400, response.status_code)
        self.assertIn(str(not_allowed.pk), response.data["message"])
        self.assertNotIn("group_not_allowed_report", response.data["message"])

        response = APIClient().post(
            "/api/reports/", values | {"shared_with_authorization_groups": [allowed.pk]}, format="json"
        )
        self.assertEqual(201, response.status_code, response.data)
        self.assertEqual([allowed.pk], response.data["shared_with_authorization_groups"])

        # After leaving the group, the owner still sees its name to be able to remove the share
        Authorization_Group_Member.objects.filter(authorization_group=allowed, user=self.user).delete()
        response = APIClient().get(f"/api/reports/{response.data['id']}/")
        self.assertEqual(
            [{"id": allowed.pk, "name": "group_allowed_report"}], response.data["shared_with_authorization_groups_data"]
        )

    def test_shared_report_for_authorization_group_member(self):
        authorization_group = self._authorization_group("group_shared_report")
        report = self._create_report(self.other_user, columns=["title"], query="ordering=title")
        report.shared_with_authorization_groups.add(authorization_group)
        # Shared directly and via the group, listed once
        report.shared_with.add(self.user)

        response = APIClient().get("/api/reports/")
        self.assertEqual(200, response.status_code)
        self.assertEqual([report.pk], [r["id"] for r in response.data["results"]])
        self.assertEqual("other_report@example.com", response.data["results"][0]["shared_by"])

        report.shared_with.remove(self.user)
        response = APIClient().get(f"/api/reports/{report.pk}/run/")
        self.assertEqual(200, response.status_code)
        self.assertEqual([["Title"], ["a critical"], ["a low"]], self._csv_rows(response))

        response = APIClient().patch(f"/api/reports/{report.pk}/", {"name": "Renamed"}, format="json")
        self.assertEqual(404, response.status_code)
        response = APIClient().delete(f"/api/reports/{report.pk}/")
        self.assertEqual(404, response.status_code)

    def test_list_filter_shared(self):
        own = self._create_report(self.user, name="Own")
        shared = self._create_report(self.other_user, name="Shared")
        shared.shared_with.add(self.user)

        for query, expected in [
            ("shared=true", [shared]),
            ("shared=false", [own]),
            (f"shared_by={self.other_user.pk}", [shared]),
            (f"shared_by={self.user.pk}", [own]),
        ]:
            with self.subTest(query=query):
                response = APIClient().get(f"/api/reports/?{query}")

                self.assertEqual(200, response.status_code)
                self.assertEqual([report.pk for report in expected], [r["id"] for r in response.data["results"]])
