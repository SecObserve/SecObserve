from os import path

from application.core.models import Product
from application.core.types import Severity
from application.import_observations.parsers.sarif.parser import SARIFParser
from application.import_observations.services.parser_detector import detect_parser
from unittests.base_test_case import ParserTestCase


class TestSarifParser(ParserTestCase):
    def test_checkov(self):
        with open(path.dirname(__file__) + "/files/checkov.sarif") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("SARIF", parser.name)
            self.assertIsInstance(parser_instance, SARIFParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("Checkov / 2.1.277", scanner)
            self.assertEqual(4, len(observations))

            observation = observations[0]
            self.assertEqual("Checkov / 2.1.277", observation.scanner)
            self.assertEqual(
                "Ensure that HEALTHCHECK instructions have been added to container images",
                observation.title,
            )
            description = """Ensure that HEALTHCHECK instructions have been added to container images

"""
            self.assertEqual(description, observation.description)
            self.assertEqual("frontend/docker/Dockerfile", observation.origin_source_file)
            self.assertEqual(1, observation.origin_source_line_start)
            self.assertEqual(41, observation.origin_source_line_end)
            self.assertEqual(Severity.SEVERITY_HIGH, observation.parser_severity)
            self.assertEqual(
                "https://docs.bridgecrew.io/docs/ensure-that-healthcheck-instructions-have-been-added-to-container-images",
                observation.unsaved_references[0],
            )
            self.assertEqual("Rule", observation.unsaved_evidences[0][0])
            self.assertIn('"id": "CKV_DOCKER_2"', observation.unsaved_evidences[0][1])
            self.assertEqual("Result", observation.unsaved_evidences[1][0])
            self.assertIn('"ruleId": "CKV_DOCKER_2"', observation.unsaved_evidences[1][1])

    def test_eslint(self):
        with open(path.dirname(__file__) + "/files/eslint.sarif") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("SARIF", parser.name)
            self.assertIsInstance(parser_instance, SARIFParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("ESLint / 8.25.0", scanner)
            self.assertEqual(5, len(observations))

            observation = observations[0]
            self.assertEqual("ESLint / 8.25.0", observation.scanner)
            self.assertEqual("@typescript-eslint/no-unused-vars", observation.title)
            description = """'locale' is defined but never used.

**Rule short description:** Disallow unused variables

"""
            self.assertEqual(description, observation.description)
            self.assertEqual(
                "file:///home/stefanf/workspace/SecObserve/frontend/src/App.tsx",
                observation.origin_source_file,
            )
            self.assertEqual(19, observation.origin_source_line_start)
            self.assertEqual(19, observation.origin_source_line_end)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)
            self.assertEqual(
                "https://typescript-eslint.io/rules/no-unused-vars",
                observation.unsaved_references[0],
            )
            self.assertEqual("Rule", observation.unsaved_evidences[0][0])
            self.assertIn(
                '"id": "@typescript-eslint/no-unused-vars"',
                observation.unsaved_evidences[0][1],
            )
            self.assertEqual("Result", observation.unsaved_evidences[1][0])
            self.assertIn(
                '"ruleId": "@typescript-eslint/no-unused-vars"',
                observation.unsaved_evidences[1][1],
            )

    def test_bandit(self):
        with open(path.dirname(__file__) + "/files/bandit.sarif") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("SARIF", parser.name)
            self.assertIsInstance(parser_instance, SARIFParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("Bandit", scanner)
            self.assertEqual(2, len(observations))

            observation = observations[0]
            self.assertEqual("Bandit", observation.scanner)
            self.assertEqual("hardcoded_bind_all_interfaces", observation.title)
            description = """Possible binding to all interfaces.

**Snippet:** `ALLOWED_HOSTS = env("ALLOWED_HOSTS", default=["localhost", "0.0.0.0", "127.0.0.1"])`

**Issue_Confidence:** MEDIUM

**Issue_Severity:** MEDIUM

"""
            self.assertEqual(description, observation.description)
            self.assertEqual("backend/config/settings/dist.py", observation.origin_source_file)
            self.assertEqual(14, observation.origin_source_line_start)
            self.assertIsNone(observation.origin_source_line_end)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)
            self.assertEqual(
                "https://bandit.readthedocs.io/en/1.7.4/plugins/b104_hardcoded_bind_all_interfaces.html",
                observation.unsaved_references[0],
            )
            self.assertEqual("Rule", observation.unsaved_evidences[0][0])
            self.assertIn('"id": "B104"', observation.unsaved_evidences[0][1])
            self.assertEqual("Result", observation.unsaved_evidences[1][0])
            self.assertIn('"ruleId": "B104"', observation.unsaved_evidences[1][1])

    def test_kics(self):
        with open(path.dirname(__file__) + "/files/kics.sarif") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("SARIF", parser.name)
            self.assertIsInstance(parser_instance, SARIFParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("KICS / development", scanner)
            self.assertEqual(2, len(observations))

            observation = observations[0]
            self.assertEqual("KICS / development", observation.scanner)
            self.assertEqual("Docker Socket Mounted In Container", observation.title)
            description = """There is a docker socket named 'docker.sock' mounted in a volume

**Rule full description:** Docker socket docker.sock should not be mounted on host. If the docker socket is mounted, it can allow its processes to execute docker commands.

"""
            self.assertEqual(description, observation.description)
            self.assertEqual("docker-compose-prod-postgres.yml", observation.origin_source_file)
            self.assertEqual(34, observation.origin_source_line_start)
            self.assertIsNone(observation.origin_source_line_end)
            self.assertEqual(Severity.SEVERITY_HIGH, observation.parser_severity)
            self.assertEqual(
                "https://docs.docker.com/compose/compose-file/#volumes",
                observation.unsaved_references[0],
            )
            self.assertEqual("Rule", observation.unsaved_evidences[0][0])
            self.assertIn(
                '"id": "d6355c88-1e8d-49e9-b2f2-f8a1ca12c75b"',
                observation.unsaved_evidences[0][1],
            )
            self.assertEqual("Result", observation.unsaved_evidences[1][0])
            self.assertIn(
                '"ruleId": "d6355c88-1e8d-49e9-b2f2-f8a1ca12c75b"',
                observation.unsaved_evidences[1][1],
            )

    def test_trivy_config(self):
        with open(path.dirname(__file__) + "/files/trivy_config.sarif") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("SARIF", parser.name)
            self.assertIsInstance(parser_instance, SARIFParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("Trivy / 0.47.0", scanner)
            self.assertEqual(1, len(observations))

            observation = observations[0]
            self.assertEqual("Trivy / 0.47.0", observation.scanner)
            self.assertEqual("Ensure that the expiration date is set on all keys", observation.title)
            description = """**Rule full description:** Expiration Date is an optional Key Vault Key behavior and is not set by default.

Set when the resource will be become inactive.

**Precision:** very-high

**Security-Severity:** 5.5

**Tags:** ['misconfiguration', 'security', 'MEDIUM']

"""
            self.assertEqual(description, observation.description)
            self.assertEqual("modules/azure-cosmosdb/main.tf", observation.origin_source_file)
            self.assertEqual(164, observation.origin_source_line_start)
            self.assertEqual(176, observation.origin_source_line_end)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)
            self.assertEqual(
                "https://avd.aquasec.com/misconfig/avd-azu-0014",
                observation.unsaved_references[0],
            )
            self.assertEqual("Rule", observation.unsaved_evidences[0][0])
            self.assertIn(
                '"id": "AVD-AZU-0014"',
                observation.unsaved_evidences[0][1],
            )
            self.assertEqual("Result", observation.unsaved_evidences[1][0])
            self.assertIn(
                '"ruleId": "AVD-AZU-0014"',
                observation.unsaved_evidences[1][1],
            )

    def test_dependency_check(self):
        with open(path.dirname(__file__) + "/files/dependency-check.sarif") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("SARIF", parser.name)
            self.assertIsInstance(parser_instance, SARIFParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("dependency-check / 8.0.1", scanner)
            self.assertEqual(3, len(observations))

            observation = observations[0]
            self.assertEqual("dependency-check / 8.0.1", observation.scanner)
            self.assertEqual("CVE-2022-42920", observation.title)
            self.assertIn(
                "CVE-2022-42920 - Apache Commons BCEL has a number of APIs",
                observation.description,
            )
            self.assertEqual("CVE-2022-42920", observation.vulnerability_id)
            self.assertEqual(9.8, observation.cvss3_score)
            self.assertEqual("org.apache.bcel:bcel", observation.origin_component_name)
            self.assertEqual("6.5.0", observation.origin_component_version)
            self.assertEqual(
                "pkg:maven/org.apache.bcel/bcel@6.5.0",
                observation.origin_component_purl,
            )
            self.assertEqual("", observation.parser_severity)

            observation = observations[1]
            self.assertEqual("CVE-2023-0044", observation.title)
            self.assertEqual(8.8, observation.cvss4_score)
            self.assertEqual(
                "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:L/VA:L/SC:L/SI:L/SA:N",
                observation.cvss4_vector,
            )
            self.assertEqual("", observation.parser_severity)

    def test_dependency_check_security_severity_is_ignored(self):
        parser = SARIFParser()
        data = {
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "dependency-check",
                            "rules": [
                                {
                                    "id": "CVE-2022-42920",
                                    "properties": {"security-severity": "9.8"},
                                }
                            ],
                        }
                    },
                    "results": [
                        {
                            "ruleId": "CVE-2022-42920",
                            "level": "warning",
                            "message": {"text": "Vulnerable dependency"},
                            "locations": [
                                {
                                    "physicalLocation": {
                                        "artifactLocation": {"uri": "lib/example.jar"},
                                        "region": {"startLine": 1},
                                    }
                                }
                            ],
                        }
                    ],
                }
            ],
        }

        observations, _ = parser.get_observations(data, Product(name="product"), None)

        self.assertEqual(1, len(observations))
        self.assertEqual(Severity.SEVERITY_MEDIUM, observations[0].parser_severity)

    def test_semgrep(self):
        with open(path.dirname(__file__) + "/files/semgrep.sarif") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("SARIF", parser.name)
            self.assertIsInstance(parser_instance, SARIFParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("semgrep / 1.16.0", scanner)
            self.assertEqual(4, len(observations))

            observation = observations[0]
            self.assertEqual("semgrep / 1.16.0", observation.scanner)
            self.assertEqual(
                "typescript.react.portability.i18next.jsx-not-internationalized.jsx-not-internationalized",
                observation.title,
            )
            self.assertIn("JSX element not internationalized:", observation.description)
            self.assertEqual(
                "frontend/src/access_control/AADSignInButton.tsx",
                observation.origin_source_file,
            )
            self.assertEqual(27, observation.origin_source_line_start)
            self.assertEqual(33, observation.origin_source_line_end)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)
            self.assertEqual(
                "https://semgrep.dev/r/typescript.react.portability.i18next.jsx-not-internationalized.jsx-not-internationalized",
                observation.unsaved_references[0],
            )
            self.assertEqual("Rule", observation.unsaved_evidences[0][0])
            self.assertIn(
                '"id": "typescript.react.portability.i18next.jsx-not-internationalized.jsx-not-internationalized"',
                observation.unsaved_evidences[0][1],
            )
            self.assertEqual("Result", observation.unsaved_evidences[1][0])
            self.assertIn(
                '"ruleId": "typescript.react.portability.i18next.jsx-not-internationalized.jsx-not-internationalized"',
                observation.unsaved_evidences[1][1],
            )

    def test_security_severity_cwe(self):
        with open(path.dirname(__file__) + "/files/security_severity_cwe.sarif") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("SARIF", parser.name)
            self.assertIsInstance(parser_instance, SARIFParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("security-severity-scanner / 1.0", scanner)
            self.assertEqual(12, len(observations))
            self.assertEqual("SQL Injection", observations[0].title)
            self.assertEqual("src/injection.py", observations[0].origin_source_file)
            self.assertEqual(10, observations[0].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_CRITICAL, observations[0].parser_severity)
            self.assertEqual(89, observations[0].cwe)
            self.assertEqual("Missing header", observations[1].title)
            self.assertEqual("src/header.py", observations[1].origin_source_file)
            self.assertEqual(3, observations[1].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_CRITICAL, observations[1].parser_severity)
            self.assertEqual(79, observations[1].cwe)
            self.assertEqual("Weird", observations[2].title)
            self.assertEqual("src/weird.py", observations[2].origin_source_file)
            self.assertEqual(7, observations[2].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observations[2].parser_severity)
            self.assertIsNone(observations[2].cwe)
            self.assertEqual("Header issue", observations[3].title)
            self.assertEqual("src/header_issue.py", observations[3].origin_source_file)
            self.assertEqual(20, observations[3].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_HIGH, observations[3].parser_severity)
            self.assertIsNone(observations[3].cwe)
            self.assertEqual("No score", observations[4].title)
            self.assertEqual("src/no_score.py", observations[4].origin_source_file)
            self.assertEqual(1, observations[4].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observations[4].parser_severity)
            self.assertIsNone(observations[4].cwe)
            self.assertEqual("Out of range", observations[5].title)
            self.assertEqual("src/out_of_range.py", observations[5].origin_source_file)
            self.assertEqual(4, observations[5].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_HIGH, observations[5].parser_severity)
            self.assertIsNone(observations[5].cwe)
            self.assertEqual("Upper bound", observations[6].title)
            self.assertEqual("src/upper_bound.py", observations[6].origin_source_file)
            self.assertEqual(2, observations[6].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_CRITICAL, observations[6].parser_severity)
            self.assertIsNone(observations[6].cwe)
            self.assertEqual("Long CWE", observations[7].title)
            self.assertEqual("src/long_cwe.py", observations[7].origin_source_file)
            self.assertEqual(6, observations[7].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observations[7].parser_severity)
            self.assertIsNone(observations[7].cwe)
            self.assertEqual("High score", observations[8].title)
            self.assertEqual("src/high_score.py", observations[8].origin_source_file)
            self.assertEqual(1, observations[8].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_HIGH, observations[8].parser_severity)
            self.assertIsNone(observations[8].cwe)
            self.assertEqual("Medium score", observations[9].title)
            self.assertEqual("src/medium_score.py", observations[9].origin_source_file)
            self.assertEqual(2, observations[9].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observations[9].parser_severity)
            self.assertIsNone(observations[9].cwe)
            self.assertEqual("Low score", observations[10].title)
            self.assertEqual("src/low_score.py", observations[10].origin_source_file)
            self.assertEqual(3, observations[10].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_LOW, observations[10].parser_severity)
            self.assertIsNone(observations[10].cwe)
            self.assertEqual("Unknown score", observations[11].title)
            self.assertEqual("src/unknown_score.py", observations[11].origin_source_file)
            self.assertEqual(4, observations[11].origin_source_line_start)
            self.assertEqual(Severity.SEVERITY_HIGH, observations[11].parser_severity)
            self.assertIsNone(observations[11].cwe)

    def test_codeql_extensions(self):
        with open(path.dirname(__file__) + "/files/codeql_extensions.sarif") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("SARIF", parser.name)
            self.assertIsInstance(parser_instance, SARIFParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("CodeQL / 2.20.0", scanner)
            self.assertEqual(2, len(observations))
            self.assertEqual("py/command-line-injection", observations[0].title)
            self.assertEqual(Severity.SEVERITY_CRITICAL, observations[0].parser_severity)
            self.assertEqual(78, observations[0].cwe)
            self.assertEqual("src/run.py", observations[0].origin_source_file)
            self.assertEqual(12, observations[0].origin_source_line_start)
            self.assertEqual("py/clear-text-logging-sensitive-data", observations[1].title)
            self.assertEqual(Severity.SEVERITY_HIGH, observations[1].parser_severity)
            self.assertEqual(312, observations[1].cwe)
            self.assertEqual("src/log.py", observations[1].origin_source_file)
            self.assertEqual(5, observations[1].origin_source_line_start)

    def test_extensions_null(self):
        parser = SARIFParser()
        data = {
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {"name": "x", "rules": None},
                        "extensions": [
                            None,
                            {"rules": None},
                            {"rules": [None, {"id": "R1", "defaultConfiguration": {"level": "error"}}]},
                        ],
                    },
                    "results": [{"ruleId": "R1", "message": {"text": "Finding"}}],
                }
            ],
        }

        observations, _ = parser.get_observations(data, Product(name="product"), None)

        self.assertEqual(1, len(observations))
        self.assertEqual(Severity.SEVERITY_HIGH, observations[0].parser_severity)

    def test_extensions_null_list(self):
        parser = SARIFParser()
        data = {
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {"driver": {"name": "x", "rules": None}, "extensions": None},
                    "results": [
                        {
                            "ruleId": "R1",
                            "level": "warning",
                            "message": {"text": "Finding"},
                        }
                    ],
                }
            ],
        }

        observations, _ = parser.get_observations(data, Product(name="product"), None)

        self.assertEqual(1, len(observations))
        self.assertEqual(Severity.SEVERITY_MEDIUM, observations[0].parser_severity)
