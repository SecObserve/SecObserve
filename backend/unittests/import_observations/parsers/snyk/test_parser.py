from copy import deepcopy
from io import StringIO
from json import dumps, load, loads
from os import path

from rest_framework.exceptions import ValidationError

from application.core.models import Observation, Product
from application.core.services.observation import normalize_observation_fields
from application.core.types import Severity
from application.import_observations.parsers.snyk.parser import SnykParser
from application.import_observations.services.parser_detector import detect_parser
from unittests.base_test_case import ParserTestCase

ERROR = {
    "ok": False,
    "error": "Could not detect supported target files in /builds/example.",
    "path": "/builds/example",
}


class TestSnykParser(ParserTestCase):
    def setUp(self):
        self.maxDiff = None

    def test_single_project(self):
        observations = self._import_file("open_source_single_project.json")

        self.assertEqual(2, len(observations))

        # Two dependency paths are merged into one observation
        observation = observations[0]
        self.assertEqual("CVE-2025-48387", observation.title)
        self.assertEqual("CVE-2025-48387", observation.vulnerability_id)
        self.assertEqual("SNYK-JS-TARFS-10293725", observation.vulnerability_id_aliases)
        self.assertEqual("Snyk", observation.scanner)
        self.assertEqual(Severity.SEVERITY_HIGH, observation.parser_severity)
        self.assertTrue(
            observation.description.startswith(
                "Improper Link Resolution Before File Access ('Link Following')\n\n## Overview\n[tar-fs]"
            )
        )
        self.assertNotIn("Exploit maturity", observation.description)
        # Fixed are 1.16.5, 2.1.3 and 3.0.9
        self.assertEqual("Upgrade tar-fs to version 2.1.3", observation.recommendation)
        self.assertEqual("tar-fs", observation.origin_component_name)
        self.assertEqual("2.1.2", observation.origin_component_version)
        self.assertEqual("pkg:npm/tar-fs@2.1.2", observation.origin_component_purl)
        dependencies = """@yao-pkg/pkg-fetch:3.5.22 --> tar-fs:2.1.2
@yao-pkg/pkg:6.5.0 --> @yao-pkg/pkg-fetch:3.5.22
@yao-pkg/pkg:6.5.0 --> prebuild-install:7.1.3
prebuild-install:7.1.3 --> tar-fs:2.1.2
v2 --> @yao-pkg/pkg:6.5.0"""
        self.assertEqual(dependencies, observation.origin_component_dependencies)
        self.assertEqual("package-lock.json", observation.origin_source_file)
        self.assertEqual("", observation.origin_docker_image_name)
        self.assertEqual("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:N", observation.cvss3_vector)
        self.assertEqual("CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:N/VI:H/VA:N/SC:N/SI:N/SA:N", observation.cvss4_vector)
        self.assertEqual(59, observation.cwe)
        self.assertEqual(
            [
                "https://security.snyk.io/vuln/SNYK-JS-TARFS-10293725",
                "https://github.com/mafintosh/tar-fs/commit/647447b572bc135c41035e82ca7b894f02b17f0f",
                "https://bugzilla.redhat.com/show_bug.cgi?id=2369875",
            ],
            observation.unsaved_references,
        )
        self.assertEqual(1, len(observation.unsaved_evidences))
        self.assertEqual("Vulnerability", observation.unsaved_evidences[0][0])
        self.assertEqual("SNYK-JS-TARFS-10293725", loads(observation.unsaved_evidences[0][1])["id"])

        # There is no CVE
        observation = observations[1]
        self.assertEqual("SNYK-JS-UGLIFYJS-1727251", observation.title)
        self.assertEqual("SNYK-JS-UGLIFYJS-1727251", observation.vulnerability_id)
        self.assertEqual("", observation.vulnerability_id_aliases)
        self.assertEqual("Upgrade uglify-js to version 3.14.3", observation.recommendation)

    def test_multiple_projects(self):
        observations = self._import_file("open_source_multiple_projects.json")

        # The license issues in both projects are skipped
        self.assertEqual(
            [
                ("CVE-2021-45105", "org.apache.logging.log4j:log4j-core", "pom.xml"),
                ("SNYK-JAVA-ORGSPRINGFRAMEWORK-31644", "org.springframework:spring-web", "pom.xml"),
                ("SNYK-GOLANG-GOPKGINYAMLV2-12330650", "gopkg.in/yaml.v2", "service/go.mod"),
            ],
            [
                (observation.title, observation.origin_component_name, observation.origin_source_file)
                for observation in observations
            ],
        )

        observation = observations[0]
        self.assertEqual("Upgrade org.apache.logging.log4j:log4j-core to version 2.17.0", observation.recommendation)
        self.assertEqual("pkg:maven/org.apache.logging.log4j/log4j-core@2.14.1", observation.origin_component_purl)
        self.assertIn("\n\n**Exploit maturity:** Proof of Concept\n\n", observation.description)

        # There is no fixed version
        self.assertEqual("", observations[1].recommendation)

        # The severity has been changed from medium to critical by a policy
        observation = observations[2]
        self.assertEqual(Severity.SEVERITY_CRITICAL, observation.parser_severity)
        self.assertEqual("", observation.recommendation)
        self.assertEqual("pkg:golang/gopkg.in/yaml.v2@v2.4.0", observation.origin_component_purl)

    def test_only_license_issues(self):
        data = self._load_file("open_source_multiple_projects.json")
        for project in data:
            project["vulnerabilities"] = [
                vulnerability for vulnerability in project["vulnerabilities"] if vulnerability.get("type") == "license"
            ]

        self.assertEqual(2, sum(len(project["vulnerabilities"]) for project in data))
        self.assertEqual([], self._get_observations(data))

    def test_container(self):
        observations = self._import_file("container.json")

        # Two operating system packages and seven vulnerabilities in application dependencies
        self.assertEqual(9, len(observations))
        for observation in observations:
            self.assertEqual("cli-grouping", observation.origin_docker_image_name)
            self.assertEqual("1.0", observation.origin_docker_image_tag)
            self.assertEqual("", observation.origin_docker_image_digest)

        observation = observations[0]
        self.assertEqual("CVE-2021-28831", observation.title)
        self.assertEqual("busybox", observation.origin_component_name)
        self.assertEqual("1.31.1-r21", observation.origin_component_version)
        self.assertEqual(
            "pkg:apk/alpine/busybox@1.31.1-r21?distro=alpine-3.12",
            observation.origin_component_purl,
        )
        self.assertEqual("Upgrade busybox to version 1.32.1-r4", observation.recommendation)
        self.assertEqual("", observation.origin_source_file)
        self.assertEqual(
            """alpine-baselayout:3.2.0-r7 --> busybox:1.31.1-r21
cli-grouping:1.0 --> alpine-baselayout:3.2.0-r7
cli-grouping:1.0 --> busybox:1.31.1-r21""",
            observation.origin_component_dependencies,
        )

        # Same vulnerability in another package
        self.assertEqual("CVE-2021-28831", observations[1].title)
        self.assertEqual("ssl_client", observations[1].origin_component_name)

        for observation in observations[2:]:
            self.assertEqual("/package.json", observation.origin_source_file)

        # Several vulnerabilities in one package
        self.assertEqual(
            ["CVE-2014-7191", "CVE-2014-10064", "CVE-2017-1000048"],
            [observation.title for observation in observations if observation.origin_component_name == "qs"],
        )

        # Several fixed versions with a direct dependency to be upgraded
        observation = observations[8]
        self.assertEqual("CVE-2017-1000048", observation.title)
        self.assertEqual("GHSA-gqgv-6jq5-jjj9, SNYK-JS-QS-10407, npm:qs:20170213", observation.vulnerability_id_aliases)
        self.assertEqual(
            "Upgrade qs to version 6.0.4\n\nUpgrade the direct dependency `express@2.5.11` to `express@3.0.0`",
            observation.recommendation,
        )

    def test_docker_image(self):
        sha = "sha256:4bcff63911fcb4448bd4fdacec207030997caf25e9bea4045fa6c8c44de311d1"
        for project_name, image_path, expected in (
            ("docker-image|nginx", "nginx", ("nginx", "", "")),
            ("docker-image|nginx", "nginx:1.27", ("nginx", "1.27", "")),
            ("docker-image|example/app", "example/app:1.0/app", ("example/app", "1.0", "")),
            (
                "docker-image|localhost:5000/example/app",
                "localhost:5000/example/app/example/app",
                ("localhost:5000/example/app", "", ""),
            ),
            (
                "docker-image|registry.example.com/app",
                f"registry.example.com/app:1.0@{sha}/app",
                ("registry.example.com/app", "1.0", sha),
            ),
            ("docker-image|app", "docker-archive:builds/app-1.0.tar", ("app", "", "")),
            ("docker-image|app", "builds/app-1.0.tar", ("app", "", "")),
        ):
            with self.subTest(image_path):
                data = self._load_file("container.json")
                data["projectName"] = project_name
                data["path"] = image_path
                observation = self._get_observations(data)[0]
                self.assertEqual(
                    expected,
                    (
                        observation.origin_docker_image_name,
                        observation.origin_docker_image_tag,
                        observation.origin_docker_image_digest,
                    ),
                )

    def test_binary_in_container(self):
        # Binaries like Node.js have no distribution and only a pseudo dependency path
        data = self._load_file("container.json")
        data["vulnerabilities"] = [
            data["vulnerabilities"][0]
            | {"packageManager": "upstream", "name": "node", "version": "10.4.0", "from": ["Upstream", "node@10.4.0"]}
        ]
        observation = self._get_observations(data)[0]

        self.assertEqual("node", observation.origin_component_name)
        self.assertEqual("", observation.origin_component_purl)
        self.assertEqual("Upstream --> node:10.4.0", observation.origin_component_dependencies)

    def test_no_vulnerabilities(self):
        data = self._load_file("open_source_multiple_projects.json")[2]

        self.assertEqual([], self._get_observations(data))

    def test_multiple_cves(self):
        data = self._load_file("open_source_single_project.json")
        for vulnerability in data["vulnerabilities"]:
            vulnerability["identifiers"]["CVE"] = ["CVE-2025-48387", "CVE-2024-12905"]
        observation = self._get_observations(data)[0]

        self.assertEqual("SNYK-JS-TARFS-10293725", observation.title)
        self.assertEqual("SNYK-JS-TARFS-10293725", observation.vulnerability_id)
        self.assertEqual("CVE-2024-12905, CVE-2025-48387", observation.vulnerability_id_aliases)

    def test_same_cve_in_different_snyk_vulnerabilities(self):
        data = self._load_file("open_source_single_project.json")
        vulnerability = deepcopy(data["vulnerabilities"][0])
        vulnerability["id"] = "SNYK-JS-TARFS-1"
        vulnerability["severity"] = "critical"
        vulnerability["references"] = [{"title": "Advisory", "url": "https://example.com/advisory"}]
        data["vulnerabilities"].append(vulnerability)
        observations = self._get_observations(data)

        self.assertEqual(2, len(observations))
        self.assertEqual("CVE-2025-48387", observations[0].title)
        self.assertEqual(Severity.SEVERITY_CRITICAL, observations[0].parser_severity)
        self.assertEqual("SNYK-JS-TARFS-1, SNYK-JS-TARFS-10293725", observations[0].vulnerability_id_aliases)
        self.assertEqual(
            [
                "https://security.snyk.io/vuln/SNYK-JS-TARFS-1",
                "https://example.com/advisory",
                "https://security.snyk.io/vuln/SNYK-JS-TARFS-10293725",
                "https://github.com/mafintosh/tar-fs/commit/647447b572bc135c41035e82ca7b894f02b17f0f",
                "https://bugzilla.redhat.com/show_bug.cgi?id=2369875",
            ],
            observations[0].unsaved_references,
        )

    def test_missing_values(self):
        # Values can be null for Linux packages, see snyk container test
        data = self._load_file("container.json")
        data["vulnerabilities"][0] |= {"identifiers": None, "CVSSv3": None, "cvssScore": None, "references": None}
        observation = self._get_observations(data)[0]

        self.assertEqual("SNYK-ALPINE312-BUSYBOX-1089799", observation.title)
        self.assertEqual("", observation.cvss3_vector)
        self.assertIsNone(observation.cwe)
        self.assertEqual(
            ["https://security.snyk.io/vuln/SNYK-ALPINE312-BUSYBOX-1089799"], observation.unsaved_references
        )

    def test_fixed_versions(self):
        for version, fixed_in, expected in (
            ("3.0.0", ["1.16.5", "2.1.3", "3.0.9"], "Upgrade tar-fs to version 3.0.9"),
            ("2.3.20.1", ["2.3.24.3", "2.3.28"], "Upgrade tar-fs to version 2.3.24.3 or 2.3.28"),
            ("2.10.5", ["2.6.7.4", "2.9.10.7", "2.10.5.1"], "Upgrade tar-fs to version 2.10.5.1"),
            ("3.2.6.RELEASE", ["3.1.0.RELEASE", "3.2.10.RELEASE"], "Upgrade tar-fs to version 3.2.10.RELEASE"),
            # Variants of the same release
            ("29.0-jre", ["30.0-android", "30.0-jre"], "Upgrade tar-fs to version 30.0-jre"),
            ("22.0", ["30.0-android", "30.0-jre"], "Upgrade tar-fs to version 30.0-android or 30.0-jre"),
            ("0.9.0", ["1.0.0-beta.1", "1.0.0"], "Upgrade tar-fs to version 1.0.0"),
            # There is no newer version with a fix
            ("4.0.0", ["1.16.5", "2.1.3", "3.0.9"], ""),
            ("2.1.2", [], ""),
        ):
            with self.subTest(version):
                data = self._load_file("open_source_single_project.json")
                data["vulnerabilities"] = data["vulnerabilities"][:1]
                data["vulnerabilities"][0] |= {"version": version, "fixedIn": fixed_in}
                self.assertEqual(expected, self._get_observations(data)[0].recommendation)

    def test_golang_version(self):
        for version, expected in (
            ("2.4.0", "pkg:golang/gopkg.in/yaml.v2@v2.4.0"),
            ("v2.4.0", "pkg:golang/gopkg.in/yaml.v2@v2.4.0"),
            ("#53403b58ad1b", "pkg:golang/gopkg.in/yaml.v2"),
        ):
            with self.subTest(version):
                data = self._load_file("open_source_multiple_projects.json")
                data[1]["vulnerabilities"][0]["version"] = version
                self.assertEqual(expected, self._get_observations(data)[2].origin_component_purl)

    def test_cocoapods_purl(self):
        for name, expected in (
            ("AFNetworking", "pkg:cocoapods/AFNetworking@3.0"),
            ("AFNetworking/Reachability", "pkg:cocoapods/AFNetworking@3.0#Reachability"),
        ):
            with self.subTest(name):
                data = self._load_file("open_source_single_project.json")
                data["vulnerabilities"][0] |= {"packageManager": "cocoapods", "name": name, "version": "3.0"}
                self.assertEqual(expected, self._get_observations(data)[0].origin_component_purl)

    def test_rpm_purl(self):
        for distribution, version, expected in (
            ("centos:8", "32:9.11-1.el8", "pkg:rpm/centos/bind-libs@9.11-1.el8?distro=centos-8&epoch=32"),
            ("rhel:8", "9.11-1.el8", "pkg:rpm/redhat/bind-libs@9.11-1.el8?distro=rhel-8"),
        ):
            with self.subTest(distribution):
                data = self._load_file("container.json")
                data["packageManager"] = "rpm"
                data["vulnerabilities"][0] |= {
                    "packageManager": distribution,
                    "name": "bind/bind-libs",
                    "version": version,
                }
                self.assertEqual(expected, self._get_observations(data)[0].origin_component_purl)

    def test_dependencies_scoped_project_without_version(self):
        data = self._load_file("open_source_single_project.json")
        data["vulnerabilities"] = data["vulnerabilities"][:1]
        data["vulnerabilities"][0]["from"] = ["@example/app", "tar-fs@2.1.2"]

        self.assertEqual("@example/app --> tar-fs:2.1.2", self._get_observations(data)[0].origin_component_dependencies)

    def test_normalized_observations(self):
        # The severity and the update impact are derived from the values of the parser
        observation = self._import_file("open_source_single_project.json")[0]
        normalize_observation_fields(observation)
        self.assertEqual(Severity.SEVERITY_HIGH, observation.current_severity)
        self.assertEqual("7.5", str(observation.cvss3_score))
        self.assertEqual("8.7", str(observation.cvss4_score))
        self.assertTrue(observation.fix_available)
        self.assertEqual(1, observation.update_impact_score)

        observation = self._import_file("container.json")[8]
        normalize_observation_fields(observation)
        self.assertEqual("cli-grouping:1.0", observation.origin_docker_image_name_tag)
        self.assertEqual("npm", observation.origin_component_purl_type)
        self.assertEqual(600, observation.update_impact_score)

        observation = self._import_file("open_source_multiple_projects.json")[1]
        normalize_observation_fields(observation)
        self.assertFalse(observation.fix_available)

    def test_error(self):
        projects = self._load_file("open_source_multiple_projects.json")
        container = self._load_file("container.json")
        container["applications"].append(ERROR)
        for data in (ERROR, [projects[0], ERROR], container):
            with self.assertRaises(ValidationError) as e:
                self._get_observations(data)
            self.assertEqual(
                "[ErrorDetail(string='Snyk could not test /builds/example: Could not detect supported target files "
                "in /builds/example.', code='invalid')]",
                str(e.exception),
            )

    def test_grouped_issues(self):
        data = self._load_file("container.json")
        data["vulnerabilities"][0] |= {"name": ["busybox/busybox"], "from": [data["vulnerabilities"][0]["from"]]}

        with self.assertRaises(ValidationError) as e:
            self._get_observations(data)
        self.assertIn("--group-issues", str(e.exception))

    def test_malformed_file(self):
        with open(path.dirname(__file__) + "/files/container.json") as testfile:
            content = testfile.read()[:-100]
        file = StringIO(content)
        file.name = "snyk.json"

        with self.assertRaises(ValidationError) as e:
            detect_parser(file)
        self.assertEqual("[ErrorDetail(string='File is not valid JSON', code='invalid')]", str(e.exception))

    def test_check_format(self):
        project = self._load_file("open_source_single_project.json")
        parser = SnykParser()

        self.assertTrue(parser.check_format(project))
        self.assertTrue(parser.check_format([project, ERROR]))

        for data in (
            [],
            {},
            "a",
            ["a"],
            [project, {}],
            {"vulnerabilities": []},
            {"bomFormat": "CycloneDX", "vulnerabilities": []},
            project | {"infrastructureAsCodeIssues": []},
            ERROR | {"infrastructureAsCodeIssues": []},
        ):
            with self.subTest(dumps(data)[:80]):
                self.assertFalse(parser.check_format(data))

    def _load_file(self, filename: str):
        with open(path.dirname(__file__) + f"/files/{filename}") as testfile:
            return load(testfile)

    def _import_file(self, filename: str) -> list[Observation]:
        return self._get_observations(self._load_file(filename))

    def _get_observations(self, data) -> list[Observation]:
        file = StringIO(dumps(data))
        file.name = "snyk.json"
        parser, parser_instance, detected_data = detect_parser(file)
        self.assertEqual("Snyk", parser.name)
        self.assertIsInstance(parser_instance, SnykParser)

        observations, scanner = parser_instance.get_observations(detected_data, Product(name="product"), None)
        self.assertEqual("Snyk", scanner)
        return observations
