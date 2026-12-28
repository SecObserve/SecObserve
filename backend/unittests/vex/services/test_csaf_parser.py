from rest_framework.exceptions import ValidationError

from application.vex.models import VEX_Statement
from application.vex.services.csaf_parser import (
    _applies_to_product,
    _get_cpe23,
    _get_impact,
    _get_justification,
    _get_remediation,
    _process_product_groups,
    parse_csaf_data,
)
from unittests.base_test_case import BaseTestCase


class TestCSAFParser(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.groups = {"GROUP-1": ["PRODUCT-1", "PRODUCT-2"]}

    def test_process_product_groups(self):
        product_tree = {
            "product_groups": [
                {"group_id": "GROUP-1", "product_ids": ["PRODUCT-1", "PRODUCT-2"]},
                {"product_ids": ["PRODUCT-3"]},
                {"group_id": "GROUP-2"},
            ]
        }

        self.assertEqual({"GROUP-1": ["PRODUCT-1", "PRODUCT-2"], "GROUP-2": []}, _process_product_groups(product_tree))

    def test_process_product_groups_empty(self):
        self.assertEqual({}, _process_product_groups({}))

    def test_applies_to_product(self):
        item = {"product_ids": ["PRODUCT-3"], "group_ids": ["GROUP-1", "GROUP-UNKNOWN"]}

        for product_id, expected in {"PRODUCT-2": True, "PRODUCT-3": True, "PRODUCT-4": False}.items():
            with self.subTest(product_id=product_id):
                self.assertEqual(expected, _applies_to_product(item, product_id, self.groups))

    def test_get_remediation_group(self):
        vulnerability = {
            "remediations": [
                {"category": "vendor_fix", "group_ids": ["GROUP-1"], "details": "Vendor fix"},
                {"category": "mitigation", "group_ids": ["GROUP-1"], "details": "Mitigation"},
            ]
        }

        self.assertEqual("Mitigation", _get_remediation(vulnerability, "PRODUCT-2", self.groups))
        self.assertEqual("", _get_remediation(vulnerability, "PRODUCT-3", self.groups))

    def test_get_justification_group(self):
        vulnerability = {"flags": [{"label": "component_not_present", "group_ids": ["GROUP-1"]}]}

        self.assertEqual("component_not_present", _get_justification(vulnerability, "PRODUCT-1", self.groups))
        self.assertEqual("", _get_justification(vulnerability, "PRODUCT-3", self.groups))

    def test_get_impact_group(self):
        vulnerability = {
            "threats": [
                {"category": "exploit_status", "group_ids": ["GROUP-1"], "details": "Exploit status"},
                {"category": "impact", "group_ids": ["GROUP-1"], "details": "Impact"},
            ]
        }

        self.assertEqual("Impact", _get_impact(vulnerability, "PRODUCT-1", self.groups))
        self.assertEqual("", _get_impact(vulnerability, "PRODUCT-3", self.groups))

    def test_get_impact_product(self):
        vulnerability = {"threats": [{"category": "impact", "product_ids": ["PRODUCT-3"], "details": "Impact"}]}

        self.assertEqual("Impact", _get_impact(vulnerability, "PRODUCT-3", self.groups))

    def test_product_status_single(self):
        for csaf_status, vex_status in {
            "known_affected": "affected",
            "first_affected": "affected",
            "last_affected": "affected",
            "known_not_affected": "not_affected",
            "under_investigation": "under_investigation",
            "fixed": "fixed",
            "first_fixed": "fixed",
            "recommended": "fixed",
        }.items():
            with self.subTest(csaf_status=csaf_status):
                self.assertEqual([vex_status], self._import_product_status(csaf_status))

    def test_product_status_recommended_does_not_override(self):
        for csaf_status, vex_status in {
            "known_affected": "affected",
            "first_affected": "affected",
            "last_affected": "affected",
            "known_not_affected": "not_affected",
            "under_investigation": "under_investigation",
        }.items():
            with self.subTest(csaf_status=csaf_status):
                self.assertEqual([vex_status], self._import_product_status("recommended", csaf_status))

    def test_product_status_duplicates(self):
        self.assertEqual(["fixed"], self._import_product_status("fixed", "first_fixed", "recommended"))

    def _import_product_status(self, *csaf_statuses: str) -> list[str]:
        parse_csaf_data(
            {
                "document": {
                    "publisher": {"category": "vendor", "name": "Example", "namespace": "https://example.com"},
                    "tracking": {"id": "EXAMPLE-1", "version": "1", "initial_release_date": "2026-12-23T00:00:00Z"},
                },
                "product_tree": {
                    "full_product_names": [
                        {
                            "product_id": "PRODUCT-1",
                            "product_identification_helper": {"purl": "pkg:rpm/suse/perl-base@5.26.1"},
                        }
                    ]
                },
                "vulnerabilities": [
                    {
                        "cve": "CVE-2026-19487",
                        "product_status": {csaf_status: ["PRODUCT-1"] for csaf_status in csaf_statuses},
                    }
                ],
            }
        )
        return list(VEX_Statement.objects.values_list("status", flat=True))


class TestCSAFParserCPE(BaseTestCase):
    def _parse(self, *products: tuple[str, dict], relationship_helper: dict | None = None) -> None:
        """Each product is a platform with the package libtirpc"""
        full_product_name = {"product_identification_helper": relationship_helper} if relationship_helper else {}
        parse_csaf_data(
            {
                "document": {
                    "publisher": {"category": "vendor", "name": "Example", "namespace": "https://example.com"},
                    "tracking": {"id": "EXAMPLE-1", "version": "1", "initial_release_date": "2026-12-23T00:00:00Z"},
                },
                "product_tree": {
                    "full_product_names": [
                        {
                            "product_id": "libtirpc",
                            "product_identification_helper": {"purl": "pkg:rpm/redhat/libtirpc"},
                        },
                        *[
                            {"product_id": product_id, "product_identification_helper": helper}
                            for product_id, helper in products
                        ],
                    ],
                    "relationships": [
                        {
                            "category": "default_component_of",
                            "full_product_name": {"product_id": f"{product_id}:libtirpc", **full_product_name},
                            "product_reference": "libtirpc",
                            "relates_to_product_reference": product_id,
                        }
                        for product_id, _ in products
                    ],
                },
                "vulnerabilities": [
                    {
                        "cve": "CVE-2018-14622",
                        "product_status": {
                            "known_affected": [f"{product_id}:libtirpc" for product_id, _ in products],
                            "fixed": [product_id for product_id, _ in products],
                        },
                    }
                ],
            }
        )

    def _statements(self) -> list[tuple]:
        return list(
            VEX_Statement.objects.order_by("id").values_list(
                "status", "product_purl", "product_cpe23", "component_purl"
            )
        )

    def test_get_cpe23(self):
        for cpe, cpe23 in {
            "cpe:/o:redhat:rhel_els:6": "cpe:2.3:o:redhat:rhel_els:6:*:*:*:*:*:*:*",
            "cpe:/o:redhat:enterprise_linux:7::client": "cpe:2.3:o:redhat:enterprise_linux:7:*:client:*:*:*:*:*",
            "cpe:/a:vendor:c%2b%2b:1.0:-": r"cpe:2.3:a:vendor:c\+\+:1.0:-:*:*:*:*:*:*",
            "cpe:/a:vendor:product:1::~~lts~linux~x64~": "cpe:2.3:a:vendor:product:1:*:*:*:lts:linux:x64:*",
            # SUSE uses the language for the name of the image
            "cpe:/o:suse:sles:15:sp1:chost-google:sles-15-sp1-v20210202": (
                "cpe:2.3:o:suse:sles:15:sp1:chost-google:sles-15-sp1-v20210202:*:*:*:*"
            ),
            "cpe:2.3:a:perl:perl:*:*:*:*:*:*:*:*": "cpe:2.3:a:perl:perl:*:*:*:*:*:*:*:*",
            "not-a-cpe": "",
            "": "",
        }.items():
            with self.subTest(cpe=cpe):
                self.assertEqual(cpe23, _get_cpe23(cpe))

    def test_product_with_cpe(self):
        self._parse(("rhel_6", {"cpe": "cpe:/o:redhat:rhel_els:6"}))

        cpe23 = "cpe:2.3:o:redhat:rhel_els:6:*:*:*:*:*:*:*"
        self.assertEqual(
            [("affected", "", cpe23, "pkg:rpm/redhat/libtirpc"), ("fixed", "", cpe23, "")],
            self._statements(),
        )

    def test_purl_wins_over_cpe(self):
        self._parse(("rhel_6", {"cpe": "cpe:/o:redhat:rhel_els:6", "purl": "pkg:generic/rhel@6"}))

        self.assertEqual(
            [
                ("affected", "pkg:generic/rhel@6", "", "pkg:rpm/redhat/libtirpc"),
                ("fixed", "pkg:generic/rhel@6", "", ""),
            ],
            self._statements(),
        )

    def test_relationship_with_cpe_keeps_component(self):
        cpe = {"cpe": "cpe:/o:redhat:rhel_els:6"}
        self._parse(("rhel_6", cpe), relationship_helper=cpe)

        self.assertEqual("pkg:rpm/redhat/libtirpc", self._statements()[0][3])

    def test_unidentified_product_is_skipped(self):
        with self.assertLogs("secobserve.vex", "WARNING") as logs:
            self._parse(("rhel_6", {"cpe": "cpe:/o:redhat:rhel_els:6"}), ("leap_16", {"cpe": None}))

        self.assertEqual(2, len(self._statements()))
        self.assertIn("https://example.com/EXAMPLE-1: skipped 2 products", logs.output[0])

    def test_only_unidentified_products_are_rejected(self):
        with self.assertRaises(ValidationError) as e:
            self._parse(("leap_16", {}))

        self.assertEqual("Product or relationship data not found for leap_16", str(e.exception.detail[0]))
