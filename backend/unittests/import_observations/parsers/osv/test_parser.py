from datetime import datetime, timezone
from json import dumps
from unittest.mock import patch

from django.core.management import call_command
from packageurl import PackageURL

from application.core.models import Branch, Product
from application.import_observations.models import OSV_Cache
from application.import_observations.parsers.osv.parser import (
    Event,
    OSV_Component,
    OSV_Vulnerability,
    OSVParser,
)
from application.licenses.models import License_Component
from unittests.base_test_case import BaseTestCase

CVSS3_VECTOR = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"
CVSS4_VECTOR = "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"


class TestOSVParser(BaseTestCase):
    def test_no_observations(self):
        parser = OSVParser()
        observations, scanner = parser.get_observations([], self.product_1, self.branch_1)

        self.assertEqual("OSV (Open Source Vulnerabilities)", scanner)
        self.assertEqual(observations, [])

    def test_java_and_python_open(self):
        call_command(
            "loaddata",
            [
                "unittests/import_observations/parsers/osv/files/fixtures_osv_cache_java_python.json",
            ],
            verbosity=0,
        )

        license_component_java = License_Component(
            product=self.product_1,
            branch=self.branch_1,
            component_name="json",
            component_version="20190722",
            component_name_version="json:20190722",
            component_type="Library",
            component_purl="pkg:maven/org.json/json@20190722?type=jar",
            component_purl_type="maven",
            component_cpe="cpe:/a:org.json:json:20190722",
            component_cyclonedx_bom_link="urn:cdx:a/1#b",
            component_dependencies="json_dependencies",
            component_url="https://github.com/stleary/JSON-java",
        )

        license_component_python = License_Component(
            product=self.product_1,
            branch=self.branch_1,
            component_name="Django",
            component_version="5.1.2",
            component_name_version="Django:5.1.2",
            component_type="Framework",
            component_purl="pkg:pypi/django@5.1.2",
            component_purl_type="pypi",
            component_dependencies="django_dependencies",
        )

        osv_components = [
            OSV_Component(
                license_component=license_component_java,
                vulnerabilities={
                    OSV_Vulnerability(
                        id="GHSA-3vqj-43w4-2q58",
                        modified=datetime(2024, 8, 7, 20, 1, 58, 452618, timezone.utc),
                    ),
                    OSV_Vulnerability(
                        id="GHSA-4jq9-2xhw-jpx7",
                        modified=datetime(2024, 10, 30, 19, 23, 43, 662562, timezone.utc),
                    ),
                },
            ),
            OSV_Component(
                license_component=license_component_python,
                vulnerabilities={
                    OSV_Vulnerability(
                        id="GHSA-m9g8-fxxm-xg86",
                        modified=datetime(2024, 12, 20, 20, 37, 27, 0, timezone.utc),
                    ),
                },
            ),
        ]

        parser = OSVParser()
        observations, scanner = parser.get_observations(osv_components, self.product_1, self.branch_1)

        self.assertEqual("OSV (Open Source Vulnerabilities)", scanner)
        self.assertEqual(len(observations), 3)

        observation = observations[0]
        self.assertEqual("CVE-2022-45688", observation.title)
        description = """json stack overflow vulnerability

A stack overflow in the XML.toJSONObject component of hutool-json v5.8.10 and org.json:json before version 20230227 allows attackers to cause a Denial of Service (DoS) via crafted JSON or XML data.

**Confidence: High** (Component found in affected versions)"""
        self.assertEqual(description, observation.description)
        self.assertEqual("", observation.recommendation)
        self.assertEqual("CVE-2022-45688", observation.vulnerability_id)
        self.assertEqual("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H", observation.cvss3_vector)
        self.assertEqual("", observation.cvss4_vector)
        self.assertEqual("GHSA-3vqj-43w4-2q58", observation.vulnerability_id_aliases)
        self.assertEqual("json", observation.origin_component_name)
        self.assertEqual("20190722", observation.origin_component_version)
        self.assertEqual("Library", observation.origin_component_type)
        self.assertEqual(
            "pkg:maven/org.json/json@20190722?type=jar",
            observation.origin_component_purl,
        )
        self.assertEqual("cpe:/a:org.json:json:20190722", observation.origin_component_cpe)
        self.assertEqual("urn:cdx:a/1#b", observation.origin_component_cyclonedx_bom_link)
        self.assertEqual("json_dependencies", observation.origin_component_dependencies)
        self.assertEqual("https://github.com/stleary/JSON-java", observation.origin_component_url)

        unsaved_references = observation.unsaved_references
        self.assertEqual(6, len(unsaved_references))
        self.assertEqual("https://nvd.nist.gov/vuln/detail/CVE-2022-45688", unsaved_references[0])

        self.assertEqual("OSV Vulnerability", observation.unsaved_evidences[0][0])
        self.assertIn("CWE-787", observation.unsaved_evidences[0][1])

        observation = observations[1]
        self.assertEqual("CVE-2023-5072", observation.title)

        observation = observations[2]
        self.assertEqual("CVE-2024-53908", observation.title)
        self.assertEqual("Update to version 5.1.4", observation.recommendation)
        self.assertEqual("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", observation.cvss3_vector)
        self.assertEqual(
            "CVSS:4.0/AV:N/AC:L/AT:P/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N/E:U",
            observation.cvss4_vector,
        )

    def test_python_fixed(self):
        call_command(
            "loaddata",
            [
                "unittests/import_observations/parsers/osv/files/fixtures_osv_cache_java_python.json",
            ],
            verbosity=0,
        )

        license_component_python = License_Component(
            product=self.product_1,
            branch=self.branch_1,
            component_name="Django",
            component_version="5.1.6",
            component_name_version="Django:5.1.6",
            component_purl="pkg:pypi/django@5.1.6",
            component_purl_type="pypi",
            component_dependencies="django_dependencies",
        )

        osv_components = [
            OSV_Component(
                license_component=license_component_python,
                vulnerabilities={
                    OSV_Vulnerability(
                        id="GHSA-m9g8-fxxm-xg86",
                        modified=datetime(2024, 12, 20, 20, 37, 27, 0, timezone.utc),
                    ),
                },
            ),
        ]

        parser = OSVParser()
        observations, scanner = parser.get_observations(osv_components, self.product_1, self.branch_1)

        self.assertEqual("OSV (Open Source Vulnerabilities)", scanner)
        self.assertEqual(len(observations), 0)

    def test_cargo_open_range(self):
        call_command(
            "loaddata",
            [
                "unittests/import_observations/parsers/osv/files/fixtures_osv_cache_cargo.json",
            ],
            verbosity=0,
        )

        license_component_cargo = License_Component(
            product=self.product_1,
            branch=self.branch_1,
            component_name="chrono",
            component_version="0.4.45",
            component_name_version="chrono:0.4.45",
            component_purl="pkg:cargo/chrono@0.4.45",
            component_purl_type="cargo",
        )

        osv_components = [
            OSV_Component(
                license_component=license_component_cargo,
                vulnerabilities={
                    OSV_Vulnerability(
                        id="RUSTSEC-2026-0543",
                        modified=datetime(2026, 11, 17, 10, 15, 2, 344000, timezone.utc),
                    ),
                },
            ),
        ]

        parser = OSVParser()
        observations, scanner = parser.get_observations(osv_components, self.product_1, self.branch_1)

        self.assertEqual("OSV (Open Source Vulnerabilities)", scanner)
        self.assertEqual(len(observations), 1)

        observation = observations[0]
        self.assertEqual("RUSTSEC-2026-0543", observation.title)
        self.assertEqual("RUSTSEC-2026-0543", observation.vulnerability_id)
        description = """chrono is unmaintained

The chrono crate is unmaintained; all versions are affected.

Recommended alternatives:

- [jiff](https://crates.io/crates/jiff)
- [time](https://crates.io/crates/time)

**Confidence: High** (Component found in affected ranges)"""
        self.assertEqual(description, observation.description)
        self.assertEqual("", observation.recommendation)
        self.assertEqual("chrono", observation.origin_component_name)
        self.assertEqual("0.4.45", observation.origin_component_version)

    @patch("application.import_observations.parsers.osv.parser.OSVParser._get_linux_package_osv_ecosystem")
    def test_linux_no_distribution(self, mock_get_linux_package_osv_ecosystem):
        mock_get_linux_package_osv_ecosystem.side_effect = self._side_effect_func

        call_command(
            "loaddata",
            [
                "unittests/import_observations/parsers/osv/files/fixtures_osv_cache_linux.json",
            ],
            verbosity=0,
        )

        self.product_1.osv_linux_distribution = ""
        self.product_1.osv_linux_release = ""
        osv_components = [self._get_osv_component_git(), self._get_osv_component_vim()]

        parser = OSVParser()
        observations, scanner = parser.get_observations(osv_components, self.product_1, None)

        self.assertEqual("OSV (Open Source Vulnerabilities)", scanner)
        self.assertEqual(len(observations), 0)

    @patch("application.import_observations.parsers.osv.parser.OSVParser._get_linux_package_osv_ecosystem")
    def test_linux_product_distribution(self, mock_get_linux_package_osv_ecosystem):
        mock_get_linux_package_osv_ecosystem.side_effect = self._side_effect_func

        call_command(
            "loaddata",
            [
                "unittests/import_observations/parsers/osv/files/fixtures_osv_cache_linux.json",
            ],
            verbosity=0,
        )

        self.product_1.osv_linux_distribution = "Debian"
        self.product_1.osv_linux_release = "12"
        osv_components = [self._get_osv_component_git(), self._get_osv_component_vim()]

        parser = OSVParser()
        observations, scanner = parser.get_observations(osv_components, self.product_1, None)

        self.assertEqual("OSV (Open Source Vulnerabilities)", scanner)

        mock_get_linux_package_osv_ecosystem.assert_called_with(
            PackageURL.from_string("pkg:deb/debian/vim@8.0.0197-2?arch=amd64&distro=debian-12.5&epoch=2"),
            "Debian:12",
        )

        self.assertEqual(len(observations), 1)

        observation = observations[0]
        self.assertEqual("CVE-2017-6349", observation.title)
        description = """An integer overflow at a u_read_undo memory allocation site would occur for vim before patch 8.0.0377, if it does not properly validate values for tree length when reading a corrupted undo file, which may lead to resultant buffer overflows.

**Confidence: High** (Component found in affected ranges)"""
        self.assertEqual(description, observation.description)
        self.assertEqual("Update to version 2:8.0.0197-3", observation.recommendation)

    def test_linux_branch_distribution(self):
        call_command(
            "loaddata",
            [
                "unittests/import_observations/parsers/osv/files/fixtures_osv_cache_linux.json",
            ],
            verbosity=0,
        )

        self.product_1.osv_linux_distribution = ""
        self.product_1.osv_linux_release = ""
        self.branch_1.osv_linux_distribution = "Debian"
        self.branch_1.osv_linux_release = "12"
        osv_components = [self._get_osv_component_git(), self._get_osv_component_vim()]

        parser = OSVParser()
        observations, scanner = parser.get_observations(osv_components, self.product_1, self.branch_1)

        self.assertEqual("OSV (Open Source Vulnerabilities)", scanner)
        self.assertEqual(len(observations), 1)

        observation = observations[0]
        self.assertEqual("CVE-2017-6349", observation.title)
        description = """An integer overflow at a u_read_undo memory allocation site would occur for vim before patch 8.0.0377, if it does not properly validate values for tree length when reading a corrupted undo file, which may lead to resultant buffer overflows.

**Confidence: High** (Component found in affected ranges)"""
        self.assertEqual(description, observation.description)
        self.assertEqual("Update to version 2:8.0.0197-3", observation.recommendation)
        self.assertEqual("ALPINE-CVE-2017-6349", observation.vulnerability_id_aliases)

    def test_linux_rpm(self):
        call_command(
            "loaddata",
            [
                "unittests/import_observations/parsers/osv/files/fixtures_osv_cache_rpm.json",
            ],
            verbosity=0,
        )

        self.product_1.osv_linux_distribution = ""
        self.product_1.osv_linux_release = ""
        self.branch_1.osv_linux_distribution = "Red Hat"
        self.branch_1.osv_linux_release = "enterprise_linux:9::appstream"
        osv_components = [self._get_osv_component_rpm()]

        parser = OSVParser()
        observations, scanner = parser.get_observations(osv_components, self.product_1, self.branch_1)

        self.assertEqual("OSV (Open Source Vulnerabilities)", scanner)
        self.assertEqual(len(observations), 1)

        observation = observations[0]
        self.assertEqual("RHSA-2023:6738", observation.title)
        description = """Red Hat Security Advisory: java-21-openjdk security and bug fix update

**Confidence: High** (Component found in affected ranges)"""
        self.assertEqual(description, observation.description)
        self.assertEqual("CVE-2023-22025, CVE-2023-22081", observation.vulnerability_id_aliases)

    def test_is_version_in_ranges_rpm_without_epoch(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:rpm/almalinux/NetworkManager@1.54.0-3.el9?distro=almalinux-9.6")
        affected = {"ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "1:1.46.0-26.el9_4"}]}]}

        self.assertFalse(parser._is_version_in_ranges(purl, "1.54.0-3.el9", affected)[0])
        self.assertTrue(parser._is_version_in_ranges(purl, "1.36.0-4.el9_0", affected)[0])
        # An explicit epoch 0 is known and compared strictly, a missing one is unknown
        self.assertTrue(parser._is_version_in_ranges(purl, "0:1.54.0-3.el9", affected)[0])

    def test_is_version_in_ranges_rpm_epoch_from_purl(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:rpm/almalinux/NetworkManager@1.54.0-3.el9?distro=almalinux-9.6&epoch=1")
        affected = {"ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "1:1.46.0-26.el9_4"}]}]}

        self.assertFalse(parser._is_version_in_ranges(purl, "1.54.0-3.el9", affected)[0])
        self.assertTrue(parser._is_version_in_ranges(purl, "1.36.0-4.el9_0", affected)[0])

    def test_is_version_in_ranges_rpm_epoch_0_from_purl(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:rpm/almalinux/NetworkManager@1.54.0-3.el9?distro=almalinux-9.6&epoch=0")
        affected = {"ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "1:1.46.0-26.el9_4"}]}]}

        self.assertTrue(parser._is_version_in_ranges(purl, "1.54.0-3.el9", affected)[0])

    def test_is_version_in_ranges_rpm_version_epoch_precedes_purl(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:rpm/almalinux/NetworkManager@1.54.0-3.el9?distro=almalinux-9.6&epoch=0")
        affected = {"ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "1:1.46.0-26.el9_4"}]}]}

        self.assertFalse(parser._is_version_in_ranges(purl, "1:1.54.0-3.el9", affected)[0])

    def test_is_version_in_ranges_rpm_invalid_epoch_in_purl(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:rpm/almalinux/NetworkManager@1.54.0-3.el9?distro=almalinux-9.6&epoch=x")
        affected = {"ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "1:1.46.0-26.el9_4"}]}]}

        self.assertFalse(parser._is_version_in_ranges(purl, "1.54.0-3.el9", affected)[0])

    def test_is_version_in_ranges_linux_packages(self):
        parser = OSVParser()
        util_linux = "pkg:deb/debian/bsdutils@2.38.1-5?epoch=1&upstream=util-linux%402.38.1-5"

        for purl, version, fixed_version, expected in (
            ("pkg:apk/alpine/busybox@1.37.0-r9", "1.37.0-r9", "1.37.0-r20", True),
            ("pkg:apk/alpine/busybox@1.37.0-r20", "1.37.0-r20", "1.37.0-r20", False),
            ("pkg:deb/debian/openssl@3.0.11-1~deb12u1", "3.0.11-1~deb12u1", "3.0.11-1~deb12u2", True),
            ("pkg:deb/debian/git@1:2.39.2-1.1", "1:2.39.2-1.1", "1:2.39.5-0+deb12u1", True),
            ("pkg:deb/debian/util-linux@2.38.1-5", "2.38.1-5", "2.38.1-5+deb12u4", True),
            ("pkg:deb/debian/util-linux@2.38.1-5%2Bdeb12u4", "2.38.1-5+deb12u4", "2.38.1-5+deb12u4", False),
            # OSV defines the introduced version "0" as before all versions, even if they sort before "0"
            ("pkg:deb/debian/abseil@0~20200923.3-2", "0~20200923.3-2", "0~20200923.3-2+deb11u1", True),
            ("pkg:deb/debian/abseil", "0~20200923.3-2+deb11u1", "0~20200923.3-2+deb11u1", False),
            # The epoch is only in the purl
            ("pkg:deb/debian/vim@9.0.1378-2?epoch=2", "9.0.1378-2", "2:8.0.0197-3", False),
            ("pkg:deb/debian/vim@9.0.1378-2?epoch=1", "9.0.1378-2", "2:8.0.0197-3", True),
            # A missing epoch is unknown, an explicit epoch 0 is compared strictly
            ("pkg:deb/debian/vim@9.0.1378-2", "9.0.1378-2", "2:8.0.0197-3", False),
            ("pkg:deb/debian/vim@9.0.1378-2", "0:9.0.1378-2", "2:8.0.0197-3", True),
            # The epoch of the binary package doesn't apply to the version of the source package
            (util_linux, "2.38.1-5", "2.38.1-5+deb12u4", True),
        ):
            with self.subTest(purl=purl, version=version):
                affected = {
                    "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": fixed_version}]}]
                }

                self.assertEqual(
                    (expected, fixed_version if expected else None),
                    parser._is_version_in_ranges(PackageURL.from_string(purl), version, affected)[:2],
                )

    def test_get_events_last_affected(self):
        affected = {
            "ranges": [
                {
                    "type": "ECOSYSTEM",
                    "events": [
                        {"introduced": "1.0.0"},
                        {"fixed": "1.2.0"},
                        {"introduced": "2.0.0"},
                        {"last_affected": "2.3.0"},
                    ],
                }
            ]
        }

        self.assertEqual(
            [
                Event("ECOSYSTEM", introduced="1.0.0", fixed="1.2.0"),
                Event("ECOSYSTEM", introduced="2.0.0", last_affected="2.3.0"),
            ],
            OSVParser()._get_events(affected),
        )

    def test_is_version_in_ranges_last_affected(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:composer/symfony/http-kernel@2.3.0")
        affected = {
            "ranges": [
                {
                    "type": "ECOSYSTEM",
                    "events": [
                        {"introduced": "1.0.0"},
                        {"fixed": "1.2.0"},
                        {"introduced": "2.0.0"},
                        {"last_affected": "2.3.0"},
                    ],
                }
            ]
        }

        self.assertEqual((True, "1.2.0"), parser._is_version_in_ranges(purl, "1.1.0", affected)[:2])
        self.assertEqual((False, None), parser._is_version_in_ranges(purl, "1.2.0", affected)[:2])
        self.assertEqual((False, None), parser._is_version_in_ranges(purl, "1.9.0", affected)[:2])
        self.assertEqual((True, None), parser._is_version_in_ranges(purl, "2.0.0", affected)[:2])
        self.assertEqual((True, None), parser._is_version_in_ranges(purl, "v2.3.0", affected)[:2])
        self.assertEqual((False, None), parser._is_version_in_ranges(purl, "2.3.1", affected)[:2])

    def test_get_events_open_range(self):
        affected = {
            "ranges": [
                {
                    "type": "ECOSYSTEM",
                    "events": [
                        {"introduced": "1.0.0"},
                        {"fixed": "1.2.0"},
                        {"introduced": "2.0.0"},
                    ],
                },
                {"type": "SEMVER", "events": [{"introduced": "0.0.0-0"}]},
                # GIT ranges cannot be evaluated, an open one is not kept
                {"type": "GIT", "repo": "https://github.com/example/example", "events": [{"introduced": "0"}]},
            ]
        }

        self.assertEqual(
            [
                Event("ECOSYSTEM", introduced="1.0.0", fixed="1.2.0"),
                Event("ECOSYSTEM", introduced="2.0.0"),
                Event("SEMVER", introduced="0.0.0-0"),
            ],
            OSVParser()._get_events(affected),
        )

    def test_is_version_in_ranges_open_range(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:cargo/chrono@0.4.45")
        affected = {"ranges": [{"type": "SEMVER", "events": [{"introduced": "0.0.0-0"}]}]}

        self.assertEqual((True, None), parser._is_version_in_ranges(purl, "0.4.45", affected)[:2])

    def test_is_version_in_ranges_open_range_after_fixed(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:composer/symfony/http-kernel@2.3.0")
        affected = {
            "ranges": [
                {
                    "type": "ECOSYSTEM",
                    "events": [
                        {"introduced": "1.0.0"},
                        {"fixed": "1.2.0"},
                        {"introduced": "2.0.0"},
                    ],
                }
            ]
        }

        self.assertEqual((False, None), parser._is_version_in_ranges(purl, "0.9.0", affected)[:2])
        self.assertEqual((True, "1.2.0"), parser._is_version_in_ranges(purl, "1.1.0", affected)[:2])
        self.assertEqual((False, None), parser._is_version_in_ranges(purl, "1.9.0", affected)[:2])
        self.assertEqual((True, None), parser._is_version_in_ranges(purl, "2.0.0", affected)[:2])
        self.assertEqual((True, None), parser._is_version_in_ranges(purl, "3.5.0", affected)[:2])

    def test_is_version_in_ranges_open_range_introduced_not_parseable(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:pypi/example@1.4.0")
        affected = {"ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "2.0.0a1"}]}]}

        self.assertEqual((None, None), parser._is_version_in_ranges(purl, "1.4.0", affected)[:2])

    def test_is_version_in_ranges_rpm_open_range(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:rpm/azurelinux/glibc@2.38-20.azl3?distro=azurelinux-3.0")
        affected = {"ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}]}]}

        self.assertTrue(parser._is_version_in_ranges(purl, "2.38-20.azl3", affected)[0])

    def test_is_version_in_ranges_rpm_last_affected(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:rpm/azurelinux/glibc@2.38-20.azl3?distro=azurelinux-3.0")
        affected = {"ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"last_affected": "2.38-21"}]}]}

        self.assertTrue(parser._is_version_in_ranges(purl, "2.38-20.azl3", affected)[0])
        self.assertTrue(parser._is_version_in_ranges(purl, "2.38-21", affected)[0])
        self.assertFalse(parser._is_version_in_ranges(purl, "2.38-22.azl3", affected)[0])

    def test_get_description_events_last_affected(self):
        description = OSVParser()._get_description(
            {"summary": "summary"},
            False,
            None,
            [
                Event("ECOSYSTEM", introduced="1.0", fixed="1.2"),
                Event("ECOSYSTEM", introduced="2.0", last_affected="2.3"),
            ],
        )

        expected_description = """summary

**Confidence: Low** (Events could not be evaluated)

**Events:**

* ECOSYSTEM: Introduced: 1.0 - Fixed: 1.2

* ECOSYSTEM: Introduced: 2.0 - Last affected: 2.3"""
        self.assertEqual(expected_description, description)

    def test_get_description_events_open_range(self):
        description = OSVParser()._get_description(
            {"summary": "summary"},
            False,
            None,
            [
                Event("ECOSYSTEM", introduced="1.0", fixed="1.2"),
                Event("ECOSYSTEM", introduced="2.0"),
            ],
        )

        expected_description = """summary

**Confidence: Low** (Events could not be evaluated)

**Events:**

* ECOSYSTEM: Introduced: 1.0 - Fixed: 1.2

* ECOSYSTEM: Introduced: 2.0 - Not fixed"""
        self.assertEqual(expected_description, description)

    def test_get_description_details_start_with_summary(self):
        details = "A flaw was found\nin GNU tar."
        for summary in ("A flaw was found", "A flaw was found\nin…"):
            with self.subTest(summary=summary):
                description = OSVParser()._get_description({"summary": summary, "details": details}, True, None, [])

                self.assertEqual(
                    f"{details}\n\n**Confidence: High** (Component found in affected versions)", description
                )

    def test_get_affected_ecosystems_packagist(self):
        parser = OSVParser()
        purl = PackageURL.from_string("pkg:composer/drupal/core@10.2.1")
        osv_vulnerability = {
            "affected": [
                {"package": {"ecosystem": "Packagist", "name": "drupal/core"}, "id": 1},
                {"package": {"ecosystem": "Packagist:https://packages.drupal.org/8", "name": "drupal/core"}, "id": 2},
                {"package": {"ecosystem": "Packagist", "name": "drupal/drupal"}, "id": 3},
                {"package": {"ecosystem": "npm", "name": "drupal/core"}, "id": 4},
            ]
        }

        affected = parser._get_affected_ecosystems(purl, osv_vulnerability, Product(), None)

        self.assertEqual([1, 2], [affected_item["id"] for affected_item in affected])

    def test_get_affected_ecosystems_docker_hardened_images(self):
        parser = OSVParser()
        osv_vulnerability = {
            "affected": [
                {"package": {"ecosystem": "Docker Hardened Images:Debian:13", "name": "iptables"}, "id": 1},
                {"package": {"ecosystem": "Docker Hardened Images:Alpine:3.23", "name": "iptables"}, "id": 2},
                {"package": {"ecosystem": "Debian:13", "name": "iptables"}, "id": 3},
                {"package": {"ecosystem": "Docker Hardened Images:Alpine:3.24", "name": "iptables"}, "id": 4},
            ]
        }
        # The namespace of the purl takes precedence over the configured distribution
        product = Product(osv_linux_distribution="Debian", osv_linux_release="13")

        for purl, expected_ids in (
            ("pkg:deb/dhi/iptables@1.8.11-2%2Bdhi1?distro=debian-13", [1]),
            ("pkg:deb/dhi/iptables@1.8.11-2%2Bdhi1?distro=dhi-13", [1]),
            ("pkg:apk/dhi/iptables@1.8.11-r0?distro=dhi-3.23", [2]),
            ("pkg:apk/dhi/iptables@1.8.11-r0?distro=dhi-3.24", [4]),
            # Without the release, the packages of all releases are found
            ("pkg:apk/dhi/iptables@1.8.11-r0", [2, 4]),
            ("pkg:deb/debian/iptables@1.8.11-2?distro=debian-13", [3]),
        ):
            with self.subTest(purl=purl):
                affected = parser._get_affected_ecosystems(
                    PackageURL.from_string(purl), osv_vulnerability, product, None
                )
                self.assertEqual(expected_ids, [affected_item["id"] for affected_item in affected])

    def test_get_affected_ecosystems_configured_distributions(self):
        parser = OSVParser()
        osv_vulnerability = {
            "affected": [
                {"package": {"ecosystem": "Azure Linux:3", "name": "openssl"}, "id": 1},
                {"package": {"ecosystem": "TuxCare:OracleLinux:7", "name": "openssl"}, "id": 2},
                {"package": {"ecosystem": "TuxCare:Maven", "name": "openssl"}, "id": 3},
            ]
        }
        purl = PackageURL.from_string("pkg:rpm/azurelinux/openssl@3.3.3-1.azl3")

        for distribution, release, expected_ids in (
            ("Azure Linux", "3", [1]),
            ("Azure Linux", "2", []),
            ("TuxCare", "OracleLinux:7", [2]),
        ):
            with self.subTest(distribution=distribution, release=release):
                product = Product(osv_linux_distribution=distribution, osv_linux_release=release)
                affected = parser._get_affected_ecosystems(purl, osv_vulnerability, product, None)
                self.assertEqual(expected_ids, [affected_item["id"] for affected_item in affected])

    def test_docker_hardened_images_affected_versions(self):
        call_command(
            "loaddata",
            [
                "unittests/import_observations/parsers/osv/files/fixtures_osv_cache_docker_hardened_images.json",
            ],
            verbosity=0,
        )

        osv_components = [
            self._get_osv_component_dhi_iptables("1.8.11-2+dhi1"),
            self._get_osv_component_dhi_iptables("1.8.11-2+dhi4"),
            # Cannot be parsed as a version, but it is not in the list of affected versions
            self._get_osv_component_dhi_iptables("1.8.11-2+deb13u0+dhi4"),
        ]

        parser = OSVParser()
        observations, _ = parser.get_observations(osv_components, self.product_1, self.branch_1)

        self.assertEqual(1, len(observations))
        observation = observations[0]
        self.assertEqual("CVE-2012-2663", observation.title)
        self.assertEqual("1.8.11-2+dhi1", observation.origin_component_version)
        self.assertEqual("DHI-cn4q-izas-s6hm-cdwh", observation.vulnerability_id_aliases)
        self.assertIn("**Confidence: High** (Component found in affected versions)", observation.description)

    def test_docker_hardened_images_fixed_version_of_release(self):
        # Taken from the advisory DHI-23n7-pxmw-vxx3-u34x, reduced to the relevant data
        modified = datetime(2026, 12, 1, tzinfo=timezone.utc)
        osv_vulnerability = {
            "id": "DHI-23n7-pxmw-vxx3-u34x",
            "affected": [
                {
                    "package": {"ecosystem": f"Docker Hardened Images:Alpine:{release}", "name": "openssl"},
                    "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": fixed_version}]}],
                    "versions": ["3.5.6-r1", "3.5.7-r0", "3.5.7-r1"],
                }
                for release, fixed_version in (("3.23", "3.5.8-r0"), ("3.24", "3.5.8-r1"))
            ],
        }
        OSV_Cache.objects.create(osv_id=osv_vulnerability["id"], modified=modified, data=dumps(osv_vulnerability))

        for version, distro, expected_recommendations in (
            ("3.5.7-r1", "dhi-3.23", ["Update to version 3.5.8-r0"]),
            ("3.5.8-r0", "dhi-3.23", []),
            ("3.5.7-r1", "dhi-3.24", ["Update to version 3.5.8-r1"]),
            ("3.5.7-r1", "dhi-3.24.1", ["Update to version 3.5.8-r1"]),
            ("3.5.8-r0", "dhi-3.24", ["Update to version 3.5.8-r1"]),
            ("3.5.8-r1", "dhi-3.24", []),
        ):
            with self.subTest(version=version, distro=distro):
                osv_component = OSV_Component(
                    license_component=License_Component(
                        component_name="openssl",
                        component_version=version,
                        component_purl=f"pkg:apk/dhi/openssl@{version}?distro={distro}",
                    ),
                    vulnerabilities={OSV_Vulnerability(id=osv_vulnerability["id"], modified=modified)},
                )
                observations, _ = OSVParser().get_observations([osv_component], self.product_1, self.branch_1)
                self.assertEqual(expected_recommendations, [observation.recommendation for observation in observations])

    def test_get_packages(self):
        dhi_debian = "Docker Hardened Images:Debian:13"
        for purl, osv_ecosystem, expected_packages in (
            ("pkg:deb/debian/libssl3@3.0.11-1?upstream=openssl", "Debian:12", [("openssl", "3.0.11-1")]),
            (
                "pkg:deb/dhi/libssl3@3.5.1-1?upstream=openssl",
                dhi_debian,
                [("libssl3", "3.5.1-1"), ("openssl", "3.5.1-1")],
            ),
            (
                "pkg:deb/dhi/bsdutils@1:2.41-5?upstream=util-linux%402.41-5",
                dhi_debian,
                [("bsdutils", "1:2.41-5"), ("util-linux", "2.41-5")],
            ),
            ("pkg:deb/dhi/openssl@3.5.1-1", dhi_debian, [("openssl", "3.5.1-1")]),
            ("pkg:deb/dhi/linux-libc-dev@6.12.1-1?upstream=linux", dhi_debian, [("linux-libc-dev", "6.12.1-1")]),
        ):
            with self.subTest(purl=purl):
                self.assertEqual(
                    expected_packages, OSVParser().get_packages(PackageURL.from_string(purl), osv_ecosystem)
                )

    def test_docker_hardened_images_source_and_binary_package(self):
        modified = datetime(2026, 12, 1, tzinfo=timezone.utc)

        def _affected(name, fixed_version):
            return {
                "package": {"ecosystem": "Docker Hardened Images:Debian:13", "name": name},
                "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": fixed_version}]}],
            }

        source = _affected("util-linux", "2.41-6")
        source_recommendation = "Update to version 2.41-6 of the source package util-linux"
        for name, affected, expected_recommendations in (
            ("source package", [source], [source_recommendation]),
            ("binary package", [_affected("bsdutils", "1:2.41-7")], ["Update to version 1:2.41-7"]),
            # The affected versions of the binary package are more specific
            ("both, binary affected", [source, _affected("bsdutils", "1:2.41-7")], ["Update to version 1:2.41-7"]),
            ("both, binary fixed", [source, _affected("bsdutils", "1:2.41-5")], []),
            ("other package", [_affected("libuuid1", "2.41-6")], []),
        ):
            with self.subTest(name=name):
                OSV_Cache.objects.update_or_create(
                    osv_id="DHI-1",
                    defaults={"modified": modified, "data": dumps({"id": "DHI-1", "affected": affected})},
                )
                osv_component = OSV_Component(
                    license_component=License_Component(
                        component_name="bsdutils",
                        component_version="1:2.41-5",
                        component_purl="pkg:deb/dhi/bsdutils@1:2.41-5?distro=dhi-13&upstream=util-linux%402.41-5",
                    ),
                    vulnerabilities={OSV_Vulnerability(id="DHI-1", modified=modified)},
                )
                observations, _ = OSVParser().get_observations([osv_component], self.product_1, self.branch_1)
                self.assertEqual(expected_recommendations, [observation.recommendation for observation in observations])

    def test_get_cvss_correctly_labelled(self):
        osv_vulnerability = {
            "severity": [
                {"type": "CVSS_V3", "score": CVSS3_VECTOR},
                {"type": "CVSS_V4", "score": CVSS4_VECTOR},
                {"type": "Ubuntu", "score": "high"},
            ]
        }

        self.assertEqual((CVSS3_VECTOR, CVSS4_VECTOR), OSVParser()._get_cvss(osv_vulnerability))

    def test_get_cvss_mislabelled_only(self):
        osv_vulnerability = {"severity": [{"type": "CVSS_V4", "score": CVSS3_VECTOR}]}

        self.assertEqual((CVSS3_VECTOR, ""), OSVParser()._get_cvss(osv_vulnerability))

    def test_get_cvss_mislabelled_does_not_overwrite_correctly_labelled(self):
        other_cvss3_vector = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:L"
        correct = {"type": "CVSS_V3", "score": CVSS3_VECTOR}
        mislabelled = {"type": "CVSS_V4", "score": other_cvss3_vector}

        self.assertEqual((CVSS3_VECTOR, ""), OSVParser()._get_cvss({"severity": [correct, mislabelled]}))
        self.assertEqual((CVSS3_VECTOR, ""), OSVParser()._get_cvss({"severity": [mislabelled, correct]}))

    def test_get_affected_cvss_list(self):
        affected = {"severity": [{"type": "CVSS_V4", "score": CVSS4_VECTOR}]}

        self.assertEqual(("", CVSS4_VECTOR), OSVParser()._get_affected_cvss(affected))

    def test_get_affected_cvss_single(self):
        affected = {"severity": {"type": "CVSS_V3", "score": CVSS4_VECTOR}}

        self.assertEqual(("", CVSS4_VECTOR), OSVParser()._get_affected_cvss(affected))

    def test_get_affected_cvss_none(self):
        self.assertEqual(("", ""), OSVParser()._get_affected_cvss({}))

    def test_linux_rpm_ecosystem_not_found(self):
        call_command(
            "loaddata",
            [
                "unittests/import_observations/parsers/osv/files/fixtures_osv_cache_rpm_ecosystem.json",
            ],
            verbosity=0,
        )

        self.product_1.osv_linux_distribution = ""
        self.product_1.osv_linux_release = ""
        self.branch_1.osv_linux_distribution = "Red Hat"
        self.branch_1.osv_linux_release = "enterprise_linux:9::appstream"
        osv_components = [self._get_osv_component_rpm_openssl()]

        parser = OSVParser()
        observations, scanner = parser.get_observations(osv_components, self.product_1, self.branch_1)

        self.assertEqual("OSV (Open Source Vulnerabilities)", scanner)
        self.assertEqual(len(observations), 0)

    def test_get_configured_osv_ecosystem(self):
        parser = OSVParser()
        product_empty = Product()
        product_distribution = Product(osv_linux_distribution="Debian")
        product_release = Product(osv_linux_distribution="Debian", osv_linux_release="11")
        branch_empty = Branch()
        branch_distribution = Branch(osv_linux_distribution="Ubuntu")
        branch_release = Branch(osv_linux_distribution="Ubuntu", osv_linux_release="22.04:LTS")

        self.assertIsNone(parser._get_configured_osv_ecosystem(product_empty, None))
        self.assertIsNone(parser._get_configured_osv_ecosystem(product_empty, branch_empty))
        self.assertEqual("Debian", parser._get_configured_osv_ecosystem(product_distribution, None))
        self.assertEqual("Debian:11", parser._get_configured_osv_ecosystem(product_release, None))
        self.assertEqual("Debian:11", parser._get_configured_osv_ecosystem(product_release, branch_empty))
        self.assertEqual("Ubuntu", parser._get_configured_osv_ecosystem(product_release, branch_distribution))
        self.assertEqual("Ubuntu:22.04:LTS", parser._get_configured_osv_ecosystem(product_release, branch_release))

    def test_get_linux_package_osv_ecosystem_already_set(self):
        parser = OSVParser()
        package_osv_ecosystem = parser._get_linux_package_osv_ecosystem(
            PackageURL.from_string(
                "pkg:apk/alpine/musl@1.2.5-r1?arch=x86_64&distro=alpine-3.20.6&distro_name=alpine-3.20"
            ),
            "Debian:12",
        )
        self.assertEqual("Debian:12", package_osv_ecosystem)

    def test_get_linux_package_osv_ecosystem_alpine_1(self):
        parser = OSVParser()
        package_osv_ecosystem = parser._get_linux_package_osv_ecosystem(
            PackageURL.from_string(
                "pkg:apk/alpine/musl@1.2.5-r1?arch=x86_64&distro=alpine-3.20.6&distro_name=alpine-3.20"
            ),
            None,
        )
        self.assertEqual("Alpine:v3.20", package_osv_ecosystem)

    def test_get_linux_package_osv_ecosystem_alpine_2(self):
        parser = OSVParser()
        package_osv_ecosystem = parser._get_linux_package_osv_ecosystem(
            PackageURL.from_string("pkg:apk/alpine/busybox-binsh@1.72.0-r12?arch=x86_64&distro=3.21.3"),
            None,
        )
        self.assertEqual("Alpine:v3.21", package_osv_ecosystem)

    def test_get_linux_package_osv_ecosystem_debian_1(self):
        parser = OSVParser()
        package_osv_ecosystem = parser._get_linux_package_osv_ecosystem(
            PackageURL.from_string("pkg:deb/debian/libtasn1-6@4.16.0-2%2Bdeb11u2?arch=amd64&distro=debian-11"),
            None,
        )
        self.assertEqual("Debian:11", package_osv_ecosystem)

    def test_get_linux_package_osv_ecosystem_debian_2(self):
        parser = OSVParser()
        package_osv_ecosystem = parser._get_linux_package_osv_ecosystem(
            PackageURL.from_string("pkg:deb/debian/coreutils@8.32-4%2Bb1?arch=amd64&distro=debian-11.11"),
            None,
        )
        self.assertEqual("Debian:11", package_osv_ecosystem)

    def test_get_linux_package_osv_ecosystem_chainguard(self):
        parser = OSVParser()
        package_osv_ecosystem = parser._get_linux_package_osv_ecosystem(
            PackageURL.from_string("pkg:apk/chainguard/nri-kafka@3.10.2-r0?arch=x86_64&distro=20230201"),
            None,
        )
        self.assertEqual("Chainguard", package_osv_ecosystem)

    def test_get_linux_package_osv_ecosystem_wolfi(self):
        parser = OSVParser()
        package_osv_ecosystem = parser._get_linux_package_osv_ecosystem(
            PackageURL.from_string("pkg:apk/wolfi/nri-kafka@3.10.2-r0?arch=x86_64&distro=20230201"),
            None,
        )
        self.assertEqual("Wolfi", package_osv_ecosystem)

    def test_get_linux_package_osv_ecosystem_ubuntu_21_04(self):
        parser = OSVParser()
        package_osv_ecosystem = parser._get_linux_package_osv_ecosystem(
            PackageURL.from_string("pkg:deb/ubuntu/zlib1g@1.2.11.dfsg-2ubuntu9?arch=amd64&distro=ubuntu-21.04&epoch=1"),
            None,
        )
        self.assertEqual("Ubuntu:21.04", package_osv_ecosystem)

    def test_get_linux_package_osv_ecosystem_ubuntu_22_10(self):
        parser = OSVParser()
        package_osv_ecosystem = parser._get_linux_package_osv_ecosystem(
            PackageURL.from_string("pkg:deb/ubuntu/zlib1g@1.2.11.dfsg-2ubuntu9?arch=amd64&distro=ubuntu-22.10&epoch=1"),
            None,
        )
        self.assertEqual("Ubuntu:22.10", package_osv_ecosystem)

    def test_get_linux_package_osv_ecosystem_ubuntu_lts(self):
        parser = OSVParser()
        package_osv_ecosystem = parser._get_linux_package_osv_ecosystem(
            PackageURL.from_string("pkg:deb/ubuntu/zlib1g@1.2.11.dfsg-2ubuntu9?arch=amd64&distro=ubuntu-22.04&epoch=1"),
            None,
        )
        self.assertEqual("Ubuntu:22.04:LTS", package_osv_ecosystem)

    def _side_effect_func(self, parsed_purl, package_osv_ecosystem):
        return package_osv_ecosystem

    def _get_osv_component_git(self):
        return OSV_Component(
            license_component=License_Component(
                product=self.product_1,
                branch=self.branch_1,
                component_name="git",
                component_version="1:2.39.5-0+deb12u1",
                component_name_version="git:1:2.39.5-0+deb12u1",
                component_purl="pkg:deb/debian/git@1:2.39.5-0%2Bdeb12u1?arch=amd64&distro=debian-12",
                component_purl_type="deb",
                component_dependencies="git_dependencies",
            ),
            vulnerabilities={
                OSV_Vulnerability(
                    id="CVE-2024-32002",
                    modified=datetime(2024, 8, 7, 20, 1, 58, 452618, timezone.utc),
                ),
            },
        )

    def _get_osv_component_vim(self):
        return OSV_Component(
            license_component=License_Component(
                product=self.product_1,
                branch=self.branch_1,
                component_name="vim",
                component_version="2:8.0.0197-2",
                component_name_version="vim:2:8.0.0197-2",
                component_purl="pkg:deb/debian/vim@8.0.0197-2?arch=amd64&distro=debian-12.5&epoch=2",
                component_purl_type="deb",
                component_dependencies="vim_dependencies",
            ),
            vulnerabilities={
                OSV_Vulnerability(
                    id="CVE-2017-6349",
                    modified=datetime(2024, 8, 7, 20, 1, 58, 452618, timezone.utc),
                ),
            },
        )

    def _get_osv_component_rpm(self):
        return OSV_Component(
            license_component=License_Component(
                product=self.product_1,
                branch=self.branch_1,
                component_name="java-21-openjdk-devel",
                component_version="21.0.0.0.35-2.el9",
                component_name_version="java-21-openjdk-devel:21.0.0.0.35-2.el9",
                component_purl="pkg:rpm/redhat/java-21-openjdk-devel@21.0.0.0.35-2.el9",
                component_purl_type="rpm",
                component_dependencies="",
            ),
            vulnerabilities={
                OSV_Vulnerability(
                    id="RHSA-2023:6738",
                    modified=datetime(2024, 8, 7, 20, 1, 58, 452618, timezone.utc),
                ),
            },
        )

    def _get_osv_component_dhi_iptables(self, version):
        return OSV_Component(
            license_component=License_Component(
                product=self.product_1,
                branch=self.branch_1,
                component_name="iptables",
                component_version=version,
                component_name_version=f"iptables:{version}",
                component_purl=f"pkg:deb/dhi/iptables@{version.replace('+', '%2B')}?distro=debian-13",
                component_purl_type="deb",
                component_dependencies="",
            ),
            vulnerabilities={
                OSV_Vulnerability(
                    id="DHI-cn4q-izas-s6hm-cdwh",
                    modified=datetime(2026, 11, 18, 18, 30, 10, 544000, timezone.utc),
                ),
            },
        )

    def _get_osv_component_rpm_openssl(self):
        return OSV_Component(
            license_component=License_Component(
                product=self.product_1,
                branch=self.branch_1,
                component_name="openssl-libs",
                component_version="1:3.2.2-6.el9_5.1",
                component_name_version="openssl-libs:1:3.2.2-6.el9_5.1",
                component_purl="pkg:rpm/redhat/openssl-libs@3.2.2-6.el9_5.1",
                component_purl_type="rpm",
                component_dependencies="",
            ),
            vulnerabilities={
                OSV_Vulnerability(
                    id="RHSA-2015:1115",
                    modified=datetime(2025, 6, 16, 6, 2, 31, 452618, timezone.utc),
                ),
            },
        )

    def test_get_osv_ecosystem(self):
        parser = OSVParser()
        red_hat = Product(osv_linux_distribution="Red Hat", osv_linux_release="enterprise_linux:9")
        debian_branch = Branch(osv_linux_distribution="Debian", osv_linux_release="12")
        cases = [
            ("pkg:pypi/django@5.1.2", Product(), None, "PyPI"),
            ("pkg:deb/dhi/openssl@3.5.1", red_hat, None, "Docker Hardened Images:Debian"),
            ("pkg:deb/dhi/openssl@3.5.1?distro=dhi-13", red_hat, None, "Docker Hardened Images:Debian:13"),
            ("pkg:deb/dhi/openssl@3.5.1?distro=debian-13", red_hat, None, "Docker Hardened Images:Debian"),
            ("pkg:apk/dhi/openssl@3.5.8-r0?distro=dhi-3.24", red_hat, None, "Docker Hardened Images:Alpine:3.24"),
            ("pkg:apk/dhi/openssl@3.5.8-r0?distro=dhi-3.24.1", red_hat, None, "Docker Hardened Images:Alpine:3.24"),
            ("pkg:apk/dhi/openssl@3.5.8-r0?distro=dhi-3", red_hat, None, "Docker Hardened Images:Alpine"),
            ("pkg:rpm/redhat/openssl@3.0.7", red_hat, None, "Red Hat:enterprise_linux:9"),
            ("pkg:deb/debian/openssl@3.0.15", red_hat, debian_branch, "Debian:12"),
            ("pkg:deb/ubuntu/openssl@3.0.2?distro=ubuntu-22.04", Product(), None, "Ubuntu:22.04:LTS"),
            ("pkg:rpm/redhat/openssl@3.0.7", Product(), None, None),
            ("pkg:generic/openssl@3.0.7", Product(), None, None),
        ]
        for purl, product, branch, expected in cases:
            with self.subTest(purl=purl):
                self.assertEqual(expected, parser.get_osv_ecosystem(PackageURL.from_string(purl), product, branch))

    def test_get_affected_ecosystems_uses_get_osv_ecosystem(self):
        product = Product(osv_linux_distribution="Debian", osv_linux_release="12")
        vulnerability = {"affected": [{"package": {"ecosystem": "Debian:12", "name": "openssl"}}]}

        affected = OSVParser()._get_affected_ecosystems(
            PackageURL.from_string("pkg:generic/openssl@3.0.15"), vulnerability, product, None
        )

        self.assertEqual([], affected)

    def test_get_package_name_and_query_version_source_package(self):
        parser = OSVParser()
        cases = [
            # The source package has the same version as the binary package
            ("pkg:deb/debian/libssl3@3.0.11-1?upstream=openssl", "Debian:12", "openssl", "3.0.11-1"),
            ("pkg:deb/ubuntu/libssl3@3.0.2-0?upstream=openssl", "Ubuntu:Pro:22.04:LTS", "openssl", "3.0.2-0"),
            ("pkg:apk/alpine/libcrypto3@3.1.4-r0?upstream=openssl", "Alpine:v3.18", "openssl", "3.1.4-r0"),
            # The source package has another version
            ("pkg:deb/debian/bsdutils@1:2.38.1-5?upstream=util-linux%402.38.1-5", "Debian", "util-linux", "2.38.1-5"),
            # The epoch is only in the purl and belongs to the version of the binary package
            ("pkg:deb/debian/diffutils@3.8-4?epoch=1", "Debian:12", "diffutils", "1:3.8-4"),
            ("pkg:deb/debian/libcrypt1@4.4.33-2?epoch=1&upstream=libxcrypt", "Debian:12", "libxcrypt", "1:4.4.33-2"),
            (
                "pkg:deb/debian/bsdutils@2.38.1-5?epoch=1&upstream=util-linux%402.38.1-5",
                "Debian:12",
                "util-linux",
                "2.38.1-5",
            ),
            # No usable source package
            ("pkg:deb/debian/libssl3@3.0.11-1", "Debian:12", "libssl3", "3.0.11-1"),
            ("pkg:deb/debian/libssl3@3.0.11-1?arch=amd64", "Debian:12", "libssl3", "3.0.11-1"),
            ("pkg:deb/debian/libssl3@3.0.11-1?upstream=%403.0.11-2", "Debian:12", "libssl3", "3.0.11-1"),
            # The source package is the kernel
            ("pkg:deb/debian/linux-libc-dev@6.1.55-1?upstream=linux", "Debian:12", "linux-libc-dev", "6.1.55-1"),
            (
                "pkg:deb/ubuntu/linux-aws-headers-5.15.0-1050@5.15.0-1050.55?upstream=linux-aws",
                "Ubuntu:22.04:LTS",
                "linux-aws-headers-5.15.0-1050",
                "5.15.0-1050.55",
            ),
            # Not a kernel, but the PAM library
            ("pkg:apk/alpine/linux-pam-dev@1.5.2-r10?upstream=linux-pam", "Alpine:v3.18", "linux-pam", "1.5.2-r10"),
            # The OSV ecosystem is unknown or doesn't list source packages only
            ("pkg:deb/debian/libssl3@3.0.11-1?upstream=openssl", None, "libssl3", "3.0.11-1"),
            ("pkg:deb/debian/libssl3@3.0.11-1?upstream=openssl", "TuxCare:Debian:10", "libssl3", "3.0.11-1"),
            ("pkg:apk/wolfi/libcrypto3@3.5.1-r0?upstream=openssl", "Wolfi", "libcrypto3", "3.5.1-r0"),
            ("pkg:maven/org.json/json@20190722?upstream=other", "Maven", "org.json:json", "20190722"),
        ]
        for purl, osv_ecosystem, expected_name, expected_version in cases:
            with self.subTest(purl=purl, osv_ecosystem=osv_ecosystem):
                parsed_purl = PackageURL.from_string(purl)
                self.assertEqual(expected_name, parser.get_package_name(parsed_purl, osv_ecosystem))
                self.assertEqual(expected_version, parser.get_query_version(parsed_purl, osv_ecosystem))


class TestOSVParserCache(BaseTestCase):
    def test_osv_cache_is_read_once_per_scan(self):
        call_command(
            "loaddata",
            [
                "unittests/import_observations/parsers/osv/files/fixtures_osv_cache_java_python.json",
            ],
            verbosity=0,
        )

        license_component_java = License_Component(
            product=self.product_1,
            branch=self.branch_1,
            component_name="json",
            component_version="20190722",
            component_name_version="json:20190722",
            component_purl="pkg:maven/org.json/json@20190722?type=jar",
            component_purl_type="maven",
        )
        java_vulnerabilities = {
            OSV_Vulnerability(
                id="GHSA-3vqj-43w4-2q58",
                modified=datetime(2024, 8, 7, 20, 1, 58, 452618, timezone.utc),
            ),
            OSV_Vulnerability(
                id="GHSA-4jq9-2xhw-jpx7",
                modified=datetime(2024, 10, 30, 19, 23, 43, 662562, timezone.utc),
            ),
        }

        # The same advisories for many components: they must not be read once per component
        osv_components = [
            OSV_Component(license_component=license_component_java, vulnerabilities=set(java_vulnerabilities))
            for _ in range(5)
        ]

        parser = OSVParser()
        with self.assertNumQueries(1):
            observations, _ = parser.get_observations(osv_components, self.product_1, self.branch_1)

        self.assertEqual(len(observations), 10)
