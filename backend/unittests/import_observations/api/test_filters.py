from unittest.mock import patch

from django.core.management import call_command
from rest_framework.test import APIClient

from application.access_control.models import User
from application.core.models import Branch, Product, Service
from application.import_observations.models import Vulnerability_Check
from application.licenses.models import License_Component
from unittests.base_test_case import BaseTestCase


class TestVulnerabilityCheckFilter(BaseTestCase):
    @classmethod
    def setUpTestData(cls):
        with patch("application.core.signals.get_current_user", return_value=None):
            call_command("loaddata", ["unittests/fixtures/unittests_fixtures.json"], verbosity=0)

        cls.user = User.objects.get(username="db_internal_read")
        cls.product = Product.objects.get(pk=1)
        cls.branch = Branch.objects.get(pk=1)
        cls.service = Service.objects.get(pk=1)

        # The numbers of the licenses are not set, like after an import with suppressed licenses
        cls.checks = {
            (branch, service): Vulnerability_Check.objects.create(
                product=cls.product, branch=branch, service=service, filename="sbom.json"
            ).pk
            for branch in (None, cls.branch)
            for service in (None, cls.service)
        }

    def _get_ids(self, **params):
        with patch(
            "application.access_control.services.api_token_authentication.APITokenAuthentication.authenticate",
            return_value=(self.user, None),
        ):
            response = APIClient().get("/api/vulnerability_checks/", {"product": self.product.pk} | params)
        self.assertEqual(200, response.status_code)
        return [vulnerability_check["id"] for vulnerability_check in response.json()["results"]]

    def _create_component(self, branch, service, filename="sbom.json"):
        License_Component.objects.create(
            product=self.product,
            branch=branch,
            origin_service=service,
            upload_filename=filename,
            component_name="lib",
            numerical_evaluation_result=3,
        )

    def test_for_license_components(self):
        self._create_component(self.branch, self.service, "other.json")
        self.assertEqual([], self._get_ids(for_license_components=True))

        for key, vulnerability_check_id in self.checks.items():
            with self.subTest(branch=key[0], service=key[1]):
                self._create_component(*key)
                self.assertEqual([vulnerability_check_id], self._get_ids(for_license_components=True))
                License_Component.objects.all().delete()

    def test_for_license_components_not_set(self):
        self.assertTrue(set(self.checks.values()) <= set(self._get_ids()))
        self.assertEqual(self._get_ids(), self._get_ids(for_license_components=False))

    def test_search(self):
        self.assertEqual(list(self.checks.values()), self._get_ids(search="sbom"))
        self.assertEqual(
            [self.checks[(self.branch, None)], self.checks[(self.branch, self.service)]],
            self._get_ids(search=f"sbom {self.branch.name}"),
        )
        self.assertEqual(
            [self.checks[(None, self.service)], self.checks[(self.branch, self.service)]],
            self._get_ids(search=f"sbom {self.service.name}"),
        )

    def test_ordering_branch_name(self):
        Vulnerability_Check.objects.all().delete()
        services = {name: Service.objects.create(product=self.product, name=name) for name in ("y", "x")}
        branches = {name: Branch.objects.create(product=self.product, name=name) for name in ("b", "a")}
        ids = {
            (branch, service, filename): Vulnerability_Check.objects.create(
                product=self.product, branch=branches[branch], service=services[service], filename=filename
            ).pk
            for branch in branches
            for service in services
            for filename in ("2.json", "1.json")
        }
        expected = [ids[key] for key in sorted(ids)]

        self.assertEqual(expected, self._get_ids(ordering="branch_name"))
        self.assertEqual(expected[::-1], self._get_ids(ordering="-branch_name"))
