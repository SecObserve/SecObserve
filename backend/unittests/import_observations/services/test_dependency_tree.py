from unittest.mock import patch

from django.core.management import call_command
from rest_framework.test import APIClient

from application.access_control.models import User
from application.core.models import Branch, Product, Service
from application.import_observations.models import Vulnerability_Check
from application.import_observations.services.dependency_tree import get_dependency_tree
from application.licenses.models import License_Component
from unittests.base_test_case import BaseTestCase


class TestDependencyTree(BaseTestCase):
    @classmethod
    def setUpTestData(cls):
        with patch("application.core.signals.get_current_user", return_value=None):
            call_command("loaddata", ["unittests/fixtures/unittests_fixtures.json"], verbosity=0)

        cls.product = Product.objects.get(pk=1)
        cls.branch = Branch.objects.get(pk=1)
        cls.vulnerability_check = Vulnerability_Check.objects.create(
            product=cls.product, branch=cls.branch, filename="sbom.json"
        )

    def _create_component(self, name, dependencies="", **kwargs):
        attributes = {"product": self.product, "branch": self.branch, "upload_filename": "sbom.json"} | kwargs
        return License_Component.objects.create(
            component_name=name,
            component_name_version=name,
            component_dependencies=dependencies,
            numerical_evaluation_result=3,
            **attributes,
        ).pk

    def test_empty(self):
        self.assertEqual(
            {"incomplete": False, "roots": [], "components": {}}, get_dependency_tree(self.vulnerability_check)
        )

    def test_tree(self):
        isolated = self._create_component("isolated")
        root = self._create_component("root")
        lib_a = self._create_component("lib_a", "root --> lib_a")
        lib_b = self._create_component("lib_b", "root --> lib_b")
        shared = self._create_component(
            "shared", "lib_a --> shared\nlib_b --> shared\nroot --> lib_a\nroot --> lib_b\nroot --> sha ..."
        )

        self.assertEqual(
            {
                "incomplete": False,
                "roots": ["root", "isolated"],
                "components": {
                    "isolated": {"id": isolated, "purl_types": [], "dependencies": []},
                    "root": {"id": root, "purl_types": [], "dependencies": ["lib_a", "lib_b"]},
                    "lib_a": {"id": lib_a, "purl_types": [], "dependencies": ["shared"]},
                    "lib_b": {"id": lib_b, "purl_types": [], "dependencies": ["shared"]},
                    "shared": {"id": shared, "purl_types": [], "dependencies": []},
                },
            },
            get_dependency_tree(self.vulnerability_check),
        )

    def test_cycle_without_root(self):
        self._create_component("root")
        self._create_component("lib_a", "lib_a --> lib_b\nlib_b --> lib_a")
        self._create_component("lib_b", "lib_a --> lib_b\nlib_b --> lib_a")

        tree = get_dependency_tree(self.vulnerability_check)

        self.assertEqual(["lib_a", "root"], tree["roots"])
        self.assertEqual(["lib_b"], tree["components"]["lib_a"]["dependencies"])
        self.assertEqual(["lib_a"], tree["components"]["lib_b"]["dependencies"])

    def test_dependency_of_cycle_is_no_root(self):
        cycle = "lib_x --> lib_y\nlib_y --> lib_x"
        self._create_component("a_child", f"lib_x --> a_child\n{cycle}")
        self._create_component("a_grandchild", f"a_child --> a_grandchild\nlib_x --> a_child\n{cycle}")
        self._create_component("lib_x", cycle)
        self._create_component("lib_y", cycle)

        self.assertEqual(["lib_x"], get_dependency_tree(self.vulnerability_check)["roots"])

    def test_sorted_case_insensitive(self):
        for name in ("Isolated_b", "isolated_a", "Root_b", "root_a"):
            self._create_component(name)
        for name in ("Lib_b", "lib_c", "lib_a"):
            self._create_component(name, f"Root_b --> {name}\nroot_a --> {name}")
        self._create_component("cycle_a", "Cycle_b --> cycle_a\ncycle_a --> Cycle_b")
        self._create_component("Cycle_b", "Cycle_b --> cycle_a\ncycle_a --> Cycle_b")

        tree = get_dependency_tree(self.vulnerability_check)

        self.assertEqual(["cycle_a", "root_a", "Root_b", "isolated_a", "Isolated_b"], tree["roots"])
        self.assertEqual(["lib_a", "Lib_b", "lib_c"], tree["components"]["root_a"]["dependencies"])

    def test_special_parents(self):
        # The parent is not a license component, is not known in the SBOM or is the component itself
        lib = self._create_component("lib", " --> lib\ncrypto --> lib\nlib --> lib")

        self.assertEqual(
            {
                "incomplete": False,
                "roots": ["crypto"],
                "components": {
                    "lib": {"id": lib, "purl_types": [], "dependencies": []},
                    "crypto": {"id": None, "purl_types": [], "dependencies": ["lib"]},
                },
            },
            get_dependency_tree(self.vulnerability_check),
        )

    def test_incomplete(self):
        self._create_component("lib_a", "root --> lib_a")
        self._create_component("shared", "root --> lib_a\nlib_a --> shared\nlib_b --> sha ...")

        tree = get_dependency_tree(self.vulnerability_check)

        self.assertTrue(tree["incomplete"])
        self.assertEqual(["shared"], tree["components"]["lib_a"]["dependencies"])

    def test_incomplete_with_direct_dependency_at_the_beginning(self):
        for case, dependencies in {
            "too many direct dependencies": "lib_a --> shared\nlib_b --> shared\nlib_c --> sha ...",
            "imported before release 1.72.0": "lib_a --> shared\nroot --> lib_a\nroot --> shared\nx --> sha ...",
        }.items():
            with self.subTest(case):
                self._create_component("shared", dependencies)
                self.assertTrue(get_dependency_tree(self.vulnerability_check)["incomplete"])
                License_Component.objects.all().delete()

    def test_purl_types(self):
        self._create_component("no_type")
        self._create_component("one_type", component_purl_type="npm")
        self._create_component("several_types", component_purl_type="pypi")
        self._create_component("several_types", component_purl_type="npm")
        self._create_component("several_types")

        self.assertEqual(
            {"no_type": [], "one_type": ["npm"], "several_types": ["npm", "pypi"]},
            {
                name: component["purl_types"]
                for name, component in get_dependency_tree(self.vulnerability_check)["components"].items()
            },
        )

    def test_other_imports_not_included(self):
        self._create_component("lib")
        self._create_component("other_file", upload_filename="other.json")
        self._create_component("other_service", origin_service=Service.objects.get(pk=1))
        self._create_component("other_branch", branch=None)

        self.assertEqual(["lib"], get_dependency_tree(self.vulnerability_check)["roots"])

    @patch("application.access_control.services.api_token_authentication.APITokenAuthentication.authenticate")
    def test_api(self, mock_authenticate):
        lib = self._create_component("lib")
        url = f"/api/vulnerability_checks/{self.vulnerability_check.pk}/dependency_tree/"

        mock_authenticate.return_value = User.objects.get(username="db_internal_read"), None
        response = APIClient().get(url)
        self.assertEqual(200, response.status_code)
        self.assertEqual(
            {
                "incomplete": False,
                "roots": ["lib"],
                "components": {"lib": {"id": lib, "purl_types": [], "dependencies": []}},
            },
            response.json(),
        )

        mock_authenticate.return_value = User.objects.get(username="db_external"), None
        self.assertEqual(404, APIClient().get(url).status_code)
