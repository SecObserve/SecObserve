from datetime import datetime, timezone
from json import loads
from os import path

from application.core.models import Product
from application.core.types import Severity
from application.import_observations.parsers.cyclone_dx.parser import CycloneDXParser
from application.import_observations.services.parser_detector import detect_parser
from unittests.base_test_case import ParserTestCase


class TestCycloneDXParser(ParserTestCase):
    def test_grype_no_bom_link(self):
        with open(path.dirname(__file__) + "/files/grype.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("grype / 0.59.1", scanner)
            self.assertEqual(8, len(observations))

            observation = observations[0]
            self.assertEqual("grype / 0.59.1", observation.scanner)
            self.assertEqual(
                "CVE-2007-4559",
                observation.title,
            )
            description = """Directory traversal vulnerability in the (1) extract and (2) extractall functions in the tarfile module in Python allows user-assisted remote attackers to overwrite arbitrary files via a .. (dot dot) sequence in filenames in a TAR archive, a related issue to CVE-2001-1267."""
            self.assertEqual(description, observation.description)
            self.assertEqual("CVE-2007-4559", observation.vulnerability_id)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)
            self.assertEqual("python", observation.origin_component_name)
            self.assertEqual("3.11.3", observation.origin_component_version)
            self.assertEqual("Application", observation.origin_component_type)
            self.assertEqual("pkg:generic/python@3.11.3", observation.origin_component_purl)
            self.assertEqual(
                "cpe:2.3:a:python_software_foundation:python:3.11.3:*:*:*:*:*:*:*",
                observation.origin_component_cpe,
            )
            self.assertEqual("", observation.origin_component_cyclonedx_bom_link)
            self.assertEqual("example/example:dev", observation.origin_docker_image_name)
            self.assertEqual("", observation.origin_docker_image_tag)
            self.assertEqual(
                "sha256:88901af20b50287be153ec4f20ed78f947eb5fa0d0a52432ced6e261b66b6cbc",
                observation.origin_docker_image_digest,
            )
            self.assertEqual(
                "http://mail.python.org/pipermail/python-dev/2007-August/074290.html",
                observation.unsaved_references[0],
            )
            self.assertEqual("Vulnerability", observation.unsaved_evidences[0][0])
            self.assertIn(
                '"ref": "pkg:generic/python@3.11.3?package-id=6116cb95a76157bb"',
                observation.unsaved_evidences[0][1],
            )
            self.assertEqual("Component", observation.unsaved_evidences[1][0])
            self.assertIn(
                '"bom-ref": "pkg:generic/python@3.11.3?package-id=6116cb95a76157bb"',
                observation.unsaved_evidences[1][1],
            )

            observation = observations[2]
            self.assertEqual("grype / 0.59.1", observation.scanner)
            self.assertEqual(
                "CVE-2022-47015",
                observation.title,
            )
            description = """MariaDB Server before 10.3.34 thru 10.9.3 is vulnerable to Denial of Service. It is possible for function spider_db_mbase::print_warnings to dereference a null pointer."""
            self.assertEqual(description, observation.description)
            self.assertEqual("CVE-2022-47015", observation.vulnerability_id)
            self.assertEqual("", observation.parser_severity)
            self.assertEqual(6.5, observation.cvss3_score)
            self.assertEqual("CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:N/I:N/A:H", observation.cvss3_vector)
            self.assertEqual("mariadb-client", observation.origin_component_name)
            self.assertEqual("10.6.12-r0", observation.origin_component_version)
            self.assertEqual("Library", observation.origin_component_type)
            self.assertEqual(
                "pkg:apk/alpine/mariadb-client@10.6.12-r0?arch=x86_64&upstream=mariadb&distro=alpine-3.17.3",
                observation.origin_component_purl,
            )
            self.assertEqual(
                "cpe:2.3:a:mariadb-client:mariadb-client:10.6.12-r0:*:*:*:*:*:*:*",
                observation.origin_component_cpe,
            )
            self.assertEqual("example/example:dev", observation.origin_docker_image_name)
            self.assertEqual("", observation.origin_docker_image_tag)
            self.assertEqual(
                "sha256:88901af20b50287be153ec4f20ed78f947eb5fa0d0a52432ced6e261b66b6cbc",
                observation.origin_docker_image_digest,
            )
            self.assertEqual(
                "https://github.com/MariaDB/server/commit/be0a46b3d52b58956fd0d47d040b9f4514406954",
                observation.unsaved_references[0],
            )
            self.assertEqual(
                "https://security.netapp.com/advisory/ntap-20230309-0009/",
                observation.unsaved_references[1],
            )
            self.assertEqual("Vulnerability", observation.unsaved_evidences[0][0])
            self.assertIn(
                '"ref": "pkg:apk/alpine/mariadb-client@10.6.12-r0?arch=x86_64&upstream=mariadb&distro=alpine-3.17.3&package-id=785616ef5bcd9445"',
                observation.unsaved_evidences[0][1],
            )
            self.assertEqual("Component", observation.unsaved_evidences[1][0])
            self.assertIn(
                '"bom-ref": "pkg:apk/alpine/mariadb-client@10.6.12-r0?arch=x86_64&upstream=mariadb&distro=alpine-3.17.3&package-id=785616ef5bcd9445"',
                observation.unsaved_evidences[1][1],
            )

    def test_grype_component_version(self):
        with open(path.dirname(__file__) + "/files/grype_2.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("grype / 0.65.1", scanner)
            self.assertEqual(1, len(observations))

            observation = observations[0]
            self.assertEqual("CVE-2018-20225", observation.vulnerability_id)
            self.assertEqual("grype / 0.65.1", observation.scanner)
            self.assertEqual("example/example-backend", observation.origin_docker_image_name)
            self.assertEqual("dev", observation.origin_docker_image_tag)
            self.assertEqual("", observation.origin_docker_image_digest)

    def test_grype_tools_components(self):
        with open(path.dirname(__file__) + "/files/grype_3.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("grype / 0.73.5", scanner)
            self.assertEqual(1, len(observations))

            observation = observations[0]
            self.assertEqual("CVE-2023-42363", observation.vulnerability_id)
            self.assertEqual("grype / 0.73.5", observation.scanner)
            self.assertEqual("example/example-backend", observation.origin_docker_image_name)
            self.assertEqual("dev", observation.origin_docker_image_tag)
            self.assertEqual("", observation.origin_docker_image_digest)

    def test_trivy_observations(self):
        self.maxDiff = None

        with open(path.dirname(__file__) + "/files/trivy.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("trivy / 0.38.3", scanner)
            self.assertEqual(2, len(observations))

            observation = observations[0]
            self.assertEqual("trivy / 0.38.3", observation.scanner)
            self.assertEqual("CVE-2023-29469", observation.title)
            description = """No description is available for this CVE."""
            self.assertEqual(description, observation.description)
            self.assertEqual("CVE-2023-29469", observation.vulnerability_id)
            self.assertEqual("GHSA-35m5-8cvj-8783, alias 2", observation.vulnerability_id_aliases)
            self.assertEqual("", observation.parser_severity)
            self.assertEqual(5.9, observation.cvss3_score)
            self.assertEqual("CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:N/I:N/A:H", observation.cvss3_vector)
            self.assertEqual("libxml2", observation.origin_component_name)
            self.assertEqual("2.10.3-r1", observation.origin_component_version)
            self.assertEqual("Library", observation.origin_component_type)
            self.assertEqual(
                "pkg:apk/alpine/libxml2@2.10.3-r1?distro=3.17.3",
                observation.origin_component_purl,
            )
            self.assertEqual(
                "urn:cdx:fa9f9148-2935-422a-b058-20afa8cafa82/99#pkg:apk/alpine/libxml2@2.10.3-r1?distro=3.17.3",
                observation.origin_component_cyclonedx_bom_link,
            )
            self.assertEqual("example/example-frontend:dev", observation.origin_docker_image_name)
            self.assertEqual("", observation.origin_docker_image_tag)
            self.assertEqual("", observation.origin_docker_image_digest)
            expected_dependencies = """alpine:3.17.3 --> libxml2:2.10.3-r1
example/example-frontend:dev --> alpine:3.17.3"""
            self.assertEqual(expected_dependencies, observation.origin_component_dependencies)
            self.assertEqual(
                "https://access.redhat.com/security/cve/CVE-2023-29469",
                observation.unsaved_references[0],
            )
            self.assertEqual("Vulnerability", observation.unsaved_evidences[0][0])
            self.assertIn(
                '"ref": "pkg:apk/alpine/libxml2@2.10.3-r1?distro=3.17.3"',
                observation.unsaved_evidences[0][1],
            )
            self.assertEqual("Component", observation.unsaved_evidences[1][0])
            self.assertIn(
                '"bom-ref": "pkg:apk/alpine/libxml2@2.10.3-r1?distro=3.17.3"',
                observation.unsaved_evidences[1][1],
            )

            observation = observations[1]
            self.assertEqual("CVE-2023-28484", observation.title)
            expected_dependencies = """alpine:3.17.3 --> busybox:1.35.0-r29
alpine:3.17.3 --> geoip:1.6.12-r3
alpine:3.17.3 --> icu-data-en:72.1-r1
alpine:3.17.3 --> icu-libs:72.1-r1
busybox:1.35.0-r29 --> icu-libs:72.1-r1
example/example-frontend:dev --> alpine:3.17.3
geoip:1.6.12-r3 --> icu-data-en:72.1-r1
icu-data-en:72.1-r1 --> geoip:1.6.12-r3
icu-data-en:72.1-r1 --> icu-libs:72.1-r1"""
            self.assertEqual(
                expected_dependencies,
                observation.origin_component_dependencies,
            )
            self.assertEqual("", observation.parser_severity)
            self.assertEqual(5.9, observation.cvss3_score)
            self.assertEqual("CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:N/I:N/A:H", observation.cvss3_vector)
            self.assertEqual(8.8, observation.cvss4_score)
            self.assertEqual(
                "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:L/VA:L/SC:L/SI:L/SA:N",
                observation.cvss4_vector,
            )

    def test_trivy_license_components(self):
        self.maxDiff = None

        with open(path.dirname(__file__) + "/files/trivy.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            license_components, scanner = parser_instance.get_license_components(data)

            self.assertEqual("trivy / 0.38.3", scanner)
            self.assertEqual(87, len(license_components))

            license_component = license_components[10]
            self.assertEqual("c-ares", license_component.component_name)
            self.assertEqual("1.18.1-r1", license_component.component_version)
            self.assertEqual("Library", license_component.component_type)
            self.assertEqual("pkg:apk/alpine/c-ares@1.18.1-r1?distro=3.17.3", license_component.component_purl)
            self.assertEqual("", license_component.component_cpe)
            self.assertEqual(
                "urn:cdx:fa9f9148-2935-422a-b058-20afa8cafa82/99#pkg:apk/alpine/c-ares@1.18.1-r1?distro=3.17.3",
                license_component.component_cyclonedx_bom_link,
            )
            dependencies = """alpine:3.17.3 --> c-ares:1.18.1-r1
example/example-frontend:dev --> alpine:3.17.3"""
            self.assertEqual(dependencies, license_component.component_dependencies)
            self.assertEqual(["MIT"], license_component.unsaved_declared_licenses)
            self.assertEqual("Component", license_component.unsaved_evidences[0][0])
            self.assertIn(
                '"bom-ref": "pkg:apk/alpine/c-ares@1.18.1-r1?distro=3.17.3"',
                license_component.unsaved_evidences[0][1],
            )

            license_component = license_components[11]
            self.assertEqual("ca-certificates", license_component.component_name)
            self.assertEqual("20220614-r4", license_component.component_version)
            self.assertEqual(["MPL-2.0", "MIT"], license_component.unsaved_declared_licenses)

            license_component = license_components[12]
            self.assertEqual("ca-certificates-bundle", license_component.component_name)
            self.assertEqual("20220614-r4", license_component.component_version)
            self.assertEqual(["MPL-2.0", "MIT"], license_component.unsaved_concluded_licenses)

    def test_trivy_source_package(self):
        with open(path.dirname(__file__) + "/files/trivy.json") as testfile:
            _, parser_instance, data = detect_parser(testfile)
            license_components, _ = parser_instance.get_license_components(data)

        purls = {component.component_name: component.component_purl for component in license_components}
        self.assertEqual("pkg:apk/alpine/libssl3@3.0.8-r3?distro=3.17.3&upstream=openssl", purls["libssl3"])

    def test_trivy_source_package_epoch_and_release(self):
        def _component(name: str, version: str, purl: str, source: dict[str, str]) -> dict:
            properties = [{"name": f"aquasecurity:trivy:{key}", "value": value} for key, value in source.items()]
            return {"type": "library", "name": name, "version": version, "purl": purl, "properties": properties}

        libcrypt1 = "pkg:deb/debian/libcrypt1@4.4.33-2?arch=amd64&distro=debian-12.15&epoch=1"
        bsdutils = "pkg:deb/debian/bsdutils@2.38.1-5%2Bdeb12u4?arch=amd64&distro=debian-12.15&epoch=1"
        data = {
            "bomFormat": "CycloneDX",
            "components": [
                _component(
                    "libcrypt1",
                    "1:4.4.33-2",
                    libcrypt1,
                    {"SrcName": "libxcrypt", "SrcVersion": "4.4.33", "SrcRelease": "2", "SrcEpoch": "1"},
                ),
                _component(
                    "bsdutils",
                    "1:2.38.1-5+deb12u4",
                    bsdutils,
                    {"SrcName": "util-linux", "SrcVersion": "2.38.1", "SrcRelease": "5+deb12u4"},
                ),
                {"type": "library", "name": "apt", "purl": "pkg:deb/debian/apt@2.6.2", "properties": None},
            ],
        }

        license_components, _ = CycloneDXParser().get_license_components(data)

        self.assertEqual(
            [
                f"{libcrypt1}&upstream=libxcrypt",
                f"{bsdutils}&upstream=util-linux%402.38.1-5%2Bdeb12u4",
                "pkg:deb/debian/apt@2.6.2",
            ],
            [component.component_purl for component in license_components],
        )

    def test_dependency_cycle(self):
        with open(path.dirname(__file__) + "/files/dependency_cycle.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            license_components, scanner = parser_instance.get_license_components(data)

            self.assertEqual("trivy / 0.58.0", scanner)
            self.assertEqual(2, len(license_components))

            dependencies = """a:1.0.0 --> b:1.0.0
b:1.0.0 --> a:1.0.0"""
            self.assertEqual("a", license_components[0].component_name)
            self.assertEqual(dependencies, license_components[0].component_dependencies)
            self.assertEqual("b", license_components[1].component_name)
            self.assertEqual(dependencies, license_components[1].component_dependencies)

    def test_null_values_observations(self):
        with open(path.dirname(__file__) + "/files/null_values.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("scanner", scanner)
            self.assertEqual(2, len(observations))

            observation = observations[0]
            self.assertEqual("CVE-0000-0001", observation.vulnerability_id)
            self.assertEqual("Only a detail", observation.description)
            self.assertEqual(Severity.SEVERITY_UNKNOWN, observation.parser_severity)
            self.assertIsNone(observation.cvss3_score)
            self.assertEqual("", observation.cvss3_vector)
            self.assertIsNone(observation.cwe)
            self.assertEqual("", observation.vulnerability_id_aliases)
            self.assertEqual(["https://example.com/advisory"], observation.unsaved_references)
            self.assertEqual("comp1", observation.origin_component_name)
            self.assertEqual("1.0", observation.origin_component_version)
            self.assertEqual("", observation.origin_component_type)
            self.assertEqual("", observation.origin_component_purl)
            self.assertEqual("", observation.origin_component_cpe)
            self.assertEqual("", observation.origin_component_cyclonedx_bom_link)
            self.assertEqual("root --> comp1:1.0", observation.origin_component_dependencies)

            observation = observations[1]
            self.assertEqual("CVE-0000-0003", observation.vulnerability_id)
            self.assertEqual(Severity.SEVERITY_HIGH, observation.parser_severity)
            self.assertEqual(79, observation.cwe)
            self.assertEqual("", observation.origin_component_name)
            self.assertEqual("", observation.origin_component_version)
            self.assertEqual("Library", observation.origin_component_type)

    def test_null_values_license_components(self):
        with open(path.dirname(__file__) + "/files/null_values.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            license_components, scanner = parser_instance.get_license_components(data)

            self.assertEqual("scanner", scanner)
            self.assertEqual(3, len(license_components))

            license_component = license_components[0]
            self.assertEqual("root", license_component.component_name)
            self.assertEqual("", license_component.component_version)
            self.assertEqual([], license_component.unsaved_declared_licenses)

            license_component = license_components[1]
            self.assertEqual("comp1", license_component.component_name)
            self.assertEqual(["MIT"], license_component.unsaved_declared_licenses)
            self.assertEqual("root --> comp1:1.0", license_component.component_dependencies)

            license_component = license_components[2]
            self.assertEqual("", license_component.component_name)
            self.assertEqual("", license_component.component_version)
            self.assertEqual([], license_component.unsaved_declared_licenses)
            self.assertEqual("", license_component.component_url)
            self.assertEqual("", license_component.component_copyright)

    def test_url_copyright_license_components(self):
        with open(path.dirname(__file__) + "/files/url_copyright.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            license_components, _ = parser_instance.get_license_components(data)

            self.assertEqual(4, len(license_components))

            license_component = license_components[0]
            self.assertEqual("website", license_component.component_name)
            self.assertEqual("https://website.example.com", license_component.component_url)
            self.assertEqual("Copyright (c) Website Inc.", license_component.component_copyright)

            license_component = license_components[1]
            self.assertEqual("distribution", license_component.component_name)
            self.assertEqual("", license_component.component_url)
            self.assertEqual("Copyright (c) Alice\nCopyright (c) Bob", license_component.component_copyright)

            license_component = license_components[2]
            self.assertEqual("vcs", license_component.component_name)
            self.assertEqual("", license_component.component_url)
            self.assertEqual("", license_component.component_copyright)

            license_component = license_components[3]
            self.assertEqual("nothing", license_component.component_name)
            self.assertEqual("", license_component.component_url)
            self.assertEqual("", license_component.component_copyright)

    def test_url_observations(self):
        with open(path.dirname(__file__) + "/files/url_copyright.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            observations, _ = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual(2, len(observations))

            observation = observations[0]
            self.assertEqual("website", observation.origin_component_name)
            self.assertEqual("https://website.example.com", observation.origin_component_url)

            observation = observations[1]
            self.assertEqual("nothing", observation.origin_component_name)
            self.assertEqual("", observation.origin_component_url)

    def test_null_values_top_level(self):
        with open(path.dirname(__file__) + "/files/null_values_top_level.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)
            self.assertEqual("", scanner)
            self.assertEqual([], observations)

            license_components, scanner = parser_instance.get_license_components(data)
            self.assertEqual("", scanner)
            self.assertEqual([], license_components)

    def test_jfrog_xray(self):
        with open(path.dirname(__file__) + "/files/jfrog_xray.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)
            self.assertIsInstance(parser_instance, CycloneDXParser)

            observations, _ = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual(3, len(observations))

            observation = observations[0]
            self.assertEqual("CVE-2026-00001", observation.vulnerability_id)
            self.assertEqual(9.8, observation.cvss3_score)
            self.assertEqual("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", observation.cvss3_vector)
            self.assertIsNone(observation.cwe)

            observation = observations[1]
            self.assertEqual("CVE-2026-00002", observation.vulnerability_id)
            self.assertEqual("CVSS:3.0/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N", observation.cvss3_vector)

            observation = observations[2]
            self.assertEqual("CVE-2026-00003", observation.vulnerability_id)
            self.assertEqual(5.0, observation.cvss3_score)
            self.assertEqual("", observation.cvss3_vector)

    def test_spec_1_7_observations(self):
        with open(path.dirname(__file__) + "/files/spec_1_7.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CycloneDX", parser.name)

            observations, _ = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual(2, len(observations))

            observation = observations[0]
            self.assertEqual("CVE-2026-00010", observation.vulnerability_id)
            self.assertEqual("CVSS:3.0/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N", observation.cvss3_vector)
            self.assertEqual(
                "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N", observation.cvss4_vector
            )

            observation = observations[1]
            self.assertEqual("CVE-2026-00011", observation.vulnerability_id)
            self.assertEqual("lib", observation.origin_component_name)
            self.assertEqual(Severity.SEVERITY_NONE, observation.parser_severity)

    def test_spec_1_7_license_components(self):
        with open(path.dirname(__file__) + "/files/spec_1_7.json") as testfile:
            _, parser_instance, data = detect_parser(testfile)

            license_components, _ = parser_instance.get_license_components(data)

            self.assertEqual(2, len(license_components))
            self.assertEqual(["MIT", "Apache-2.0 OR MIT"], license_components[0].unsaved_declared_licenses)
            self.assertEqual(["Apache-2.0"], license_components[0].unsaved_concluded_licenses)

            self.assertEqual("no-ref", license_components[1].component_name)
            self.assertEqual("", license_components[1].component_cyclonedx_bom_link)
            self.assertEqual("", license_components[1].component_dependencies)
            self.assertEqual(["BSD-3-Clause"], license_components[1].unsaved_declared_licenses)

    def test_cbom_license_components(self):
        with open(path.dirname(__file__) + "/files/cbom.json") as testfile:
            _, parser_instance, data = detect_parser(testfile)
            license_components, _ = parser_instance.get_license_components(data)

            self.assertEqual(
                ["/out/image.tar", "alpine-baselayout-data"],
                [license_component.component_name for license_component in license_components],
            )

    def test_cbom_crypto_assets(self):
        with open(path.dirname(__file__) + "/files/cbom.json") as testfile:
            _, parser_instance, data = detect_parser(testfile)
            crypto_assets = parser_instance.get_crypto_assets(data)

            self.assertEqual(9, len(crypto_assets))

            algorithm = crypto_assets[2]
            self.assertEqual("RSA-2048", algorithm.name)
            self.assertEqual("algorithm", algorithm.asset_type)
            self.assertEqual("", algorithm.algorithm)
            self.assertEqual("unknown", algorithm.primitive)
            self.assertEqual("", algorithm.algorithm_family)
            self.assertEqual(0, algorithm.nist_quantum_security_level)
            self.assertEqual("", algorithm.material_type)
            self.assertIsNone(algorithm.key_size)
            self.assertIsNone(algorithm.not_valid_after)
            self.assertEqual(
                "etc/ssl/certs/ca-certificates.crt\nopt/certs/rsa2048.crt\nopt/certs/rsa2048.key", algorithm.locations
            )
            self.assertEqual(
                "2048", loads(algorithm.crypto_properties)["algorithmProperties"]["parameterSetIdentifier"]
            )

            # Two different keys with the same name stay apart
            public_key_1 = crypto_assets[4]
            public_key_2 = crypto_assets[5]
            self.assertEqual("RSA-4096 public key", public_key_1.name)
            self.assertEqual("RSA-4096 public key", public_key_2.name)
            self.assertNotEqual(public_key_1.crypto_properties, public_key_2.crypto_properties)
            self.assertEqual("related-crypto-material", public_key_1.asset_type)
            self.assertEqual("public-key", public_key_1.material_type)
            self.assertEqual("", public_key_1.primitive)
            # Inherited from the algorithm
            self.assertEqual(0, public_key_1.nist_quantum_security_level)
            self.assertEqual("RSA-4096", public_key_1.algorithm)
            self.assertEqual(4096, public_key_1.key_size)
            self.assertEqual([crypto_assets[3]], public_key_1.unsaved_related_assets)
            self.assertEqual([], algorithm.unsaved_related_assets)

            certificate = crypto_assets[7]
            self.assertEqual("DigiCert TLS ECC P384 Root G5", certificate.name)
            self.assertEqual("certificate", certificate.asset_type)
            self.assertEqual("ECDSA-SHA-384", certificate.algorithm)
            self.assertEqual(0, certificate.nist_quantum_security_level)
            self.assertEqual("", certificate.material_type)
            signature_algorithm = crypto_assets[1]
            self.assertEqual("signature", signature_algorithm.primitive)
            self.assertEqual("ECDSA", signature_algorithm.algorithm_family)
            self.assertEqual(datetime(2046, 1, 14, 23, 59, 59, tzinfo=timezone.utc), certificate.not_valid_after)
            # The reference that is not in the BOM is skipped
            self.assertEqual(
                ["ECDSA-SHA-384", "EC-P-384 public key"],
                [related_asset.name for related_asset in certificate.unsaved_related_assets],
            )
            self.assertEqual(
                ["EC-P-384"], [related_asset.name for related_asset in crypto_assets[6].unsaved_related_assets]
            )

            # CycloneDX 1.6 references the algorithm with algorithmRef
            private_key = crypto_assets[8]
            self.assertEqual("RSA-2048 private key", private_key.name)
            self.assertEqual("RSA-2048", private_key.algorithm)
            self.assertEqual("private-key", private_key.material_type)
            self.assertEqual(2048, private_key.key_size)
            self.assertEqual("opt/certs/rsa2048.key", private_key.locations)
            self.assertEqual([crypto_assets[2]], private_key.unsaved_related_assets)

    def _component_relations(self, crypto_asset) -> list[tuple[str, str]]:
        return sorted(
            (relation_type, ":".join(filter(None, [component.component_name, component.component_version])))
            for relation_type, component in crypto_asset.unsaved_component_relations
        )

    def test_cbom_component_relations(self):
        with open(path.dirname(__file__) + "/files/cbom_relationships.json") as testfile:
            _, parser_instance, data = detect_parser(testfile)
            parser_instance.get_license_components(data)
            crypto_assets = parser_instance.get_crypto_assets(data)
            assets_by_name = {crypto_asset.name: crypto_asset for crypto_asset in crypto_assets}

            self.assertEqual(32, len(crypto_assets))

            certificate = assets_by_name["DigiCert Global Root G2"]
            self.assertEqual(
                [
                    ("provides", "ca-certificates-bundle:20261020-r0"),
                    ("provides", "ca-certificates:20261020-r0"),
                    ("provides", "certifi:2026.10.19"),
                    ("provides", "certifi:2026.10.23"),
                    ("provides", "certifi:2026.11.20"),
                    # The image itself, because files under /app are not owned by any package
                    ("provides", "ghcr.io/secobserve/secobserve-backend:1.69.0"),
                    ("uses", "libssl3:3.5.10-r0"),
                    # The requests of the application and the ones vendored by both pips
                    ("uses", "requests:2.34.2"),
                    ("uses", "requests:2.34.2"),
                    ("uses", "requests:2.34.2"),
                    ("uses", "truststore:0.10.4"),
                    ("uses", "truststore:0.10.5"),
                ],
                self._component_relations(certificate),
            )
            # Relations from cryptoProperties and from dependsOn are not duplicated
            self.assertEqual(
                ["RSA-PKCS1-1.5-SHA-256", "RSA-2048 public key"],
                [related_asset.name for related_asset in certificate.unsaved_related_assets],
            )

            # Not in the certifi of the application
            self.assertNotIn(
                ("provides", "certifi:2026.11.20"), self._component_relations(assets_by_name["QuoVadis Root CA 3 G3"])
            )
            self.assertEqual(
                [("provides", "ghcr.io/secobserve/secobserve-backend:1.69.0")],
                self._component_relations(assets_by_name["Baltimore CyberTrust Root"]),
            )
            self.assertEqual(
                [("provides", "cryptography:51.0.1"), ("provides", "libcrypto3:3.5.10-r0")],
                self._component_relations(assets_by_name["RSA-PKCS1-1.5-SHA-256"]),
            )

    def test_cbom_component_relations_without_license_components(self):
        with open(path.dirname(__file__) + "/files/cbom_relationships.json") as testfile:
            _, parser_instance, data = detect_parser(testfile)
            crypto_assets = parser_instance.get_crypto_assets(data)

            self.assertEqual([], [asset for asset in crypto_assets if asset.unsaved_component_relations])
            # Crypto relations don't need license components: 10 certificates x 2 and 10 keys x 1
            self.assertEqual(30, sum(len(crypto_asset.unsaved_related_assets) for crypto_asset in crypto_assets))

    def test_get_crypto_refs_spec_1_6(self):
        crypto_properties = {
            "certificateProperties": {"signatureAlgorithmRef": "sig", "subjectPublicKeyRef": "key"},
            "protocolProperties": {
                "cryptoRefArray": ["suite", "sig"],
                "cipherSuites": [{"algorithms": ["aes"]}],
            },
        }

        self.assertEqual(["sig", "key", "suite", "aes"], CycloneDXParser()._get_crypto_refs(crypto_properties))

    def test_get_crypto_refs_ikev2_and_secured_by_spec_1_6(self):
        crypto_properties = {
            "relatedCryptoMaterialProperties": {"securedBy": {"mechanism": "Software", "algorithmRef": "wrap"}},
            "protocolProperties": {"ikev2TransformTypes": {"encr": ["aes"], "ke": ["ecdh", "aes"], "esn": True}},
        }

        self.assertEqual(["wrap", "aes", "ecdh"], CycloneDXParser()._get_crypto_refs(crypto_properties))

    def test_get_crypto_refs_ikev2_spec_1_7(self):
        crypto_properties = {
            "protocolProperties": {
                "ikev2TransformTypes": {
                    "encr": [{"name": "ENCR_AES_GCM_16", "keyLength": 128, "algorithm": "aes"}],
                    "prf": [{"name": "PRF_HMAC_SHA2_256"}],
                    "auth": [{"name": "ECDSA", "algorithm": "ecdsa"}],
                }
            },
        }

        self.assertEqual(["aes", "ecdsa"], CycloneDXParser()._get_crypto_refs(crypto_properties))

    def test_crypto_assets_key_value_expiration_algorithm(self):
        key_properties = {
            "assetType": "related-crypto-material",
            "relatedCryptoMaterialProperties": {
                "type": "secret-key",
                "value": "secret",
                "expirationDate": "2030-01-01T00:00:00Z",
                # type is free text, the asset type of the referenced asset decides
                "relatedCryptographicAssets": [
                    {"type": "wrapping", "ref": "other-key"},
                    {"type": "cipher", "ref": "aes"},
                ],
            },
        }
        data = {
            "components": [
                {"type": "cryptographic-asset", "bom-ref": "key", "name": "key", "cryptoProperties": key_properties},
                {
                    "type": "cryptographic-asset",
                    "bom-ref": "other-key",
                    "name": "other key",
                    "cryptoProperties": {"assetType": "related-crypto-material"},
                },
                {
                    "type": "cryptographic-asset",
                    "bom-ref": "aes",
                    "name": "AES-256-GCM",
                    "cryptoProperties": {
                        "assetType": "algorithm",
                        "algorithmProperties": {"nistQuantumSecurityLevel": 0},
                    },
                },
                {
                    "type": "cryptographic-asset",
                    "bom-ref": "ml-kem",
                    "name": "ML-KEM-768",
                    "cryptoProperties": {
                        "assetType": "algorithm",
                        "algorithmProperties": {
                            "primitive": "kem",
                            "algorithmFamily": "ML-KEM",
                            "nistQuantumSecurityLevel": 3,
                        },
                    },
                },
                {
                    "type": "cryptographic-asset",
                    "bom-ref": "ml-kem-key",
                    "name": "ML-KEM-768 public key",
                    "cryptoProperties": {
                        "assetType": "related-crypto-material",
                        "relatedCryptoMaterialProperties": {"type": "public-key", "algorithmRef": "ml-kem"},
                    },
                },
            ]
        }

        crypto_assets = CycloneDXParser().get_crypto_assets(data)
        key = crypto_assets[0]

        self.assertNotIn("value", loads(key.crypto_properties)["relatedCryptoMaterialProperties"])
        self.assertEqual(
            "secret", data["components"][0]["cryptoProperties"]["relatedCryptoMaterialProperties"]["value"]
        )
        self.assertEqual(datetime(2030, 1, 1, tzinfo=timezone.utc), key.not_valid_after)
        self.assertEqual("AES-256-GCM", key.algorithm)
        self.assertEqual("secret-key", key.material_type)
        self.assertEqual(0, key.nist_quantum_security_level)

        self.assertEqual("kem", crypto_assets[3].primitive)
        self.assertEqual("ML-KEM", crypto_assets[3].algorithm_family)
        self.assertEqual(3, crypto_assets[3].nist_quantum_security_level)
        self.assertEqual(3, crypto_assets[4].nist_quantum_security_level)
        self.assertIsNone(crypto_assets[1].nist_quantum_security_level)

    def test_nist_quantum_security_level(self):
        parser = CycloneDXParser()

        def level(value):
            return parser._get_nist_quantum_security_level(
                {"cryptoProperties": {"algorithmProperties": {"nistQuantumSecurityLevel": value}}}
            )

        self.assertEqual(0, level(0))
        self.assertEqual(6, level(6))
        self.assertIsNone(level(7))
        self.assertIsNone(level("1"))
        self.assertIsNone(level(True))
        self.assertIsNone(parser._get_nist_quantum_security_level({}))

    def test_crypto_datetime(self):
        parser = CycloneDXParser()
        self.assertEqual(datetime(2030, 1, 1, tzinfo=timezone.utc), parser._get_datetime_or_none("2030-01-01T00:00:00"))
        self.assertIsNone(parser._get_datetime_or_none("not a date"))
        self.assertIsNone(parser._get_datetime_or_none(20300101))
        self.assertIsNone(parser._get_datetime_or_none(None))
