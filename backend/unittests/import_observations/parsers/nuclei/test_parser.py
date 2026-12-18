from json import load, loads
from os import path

from application.core.models import Product
from application.core.types import Severity
from application.import_observations.parsers.nuclei.parser import NucleiParser
from application.import_observations.services.parser_detector import detect_parser
from unittests.base_test_case import ParserTestCase


class TestNucleiParser(ParserTestCase):
    def test_nuclei(self):
        fixture_directory = path.dirname(__file__) + "/files"
        with open(fixture_directory + "/nuclei.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            with open(fixture_directory + "/nuclei.json") as fixture_file:
                fixture = load(fixture_file)

        self.assertEqual("Nuclei", parser.name)
        self.assertIsInstance(parser_instance, NucleiParser)

        observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

        self.assertEqual("Nuclei", scanner)
        self.assertEqual(16, len(observations))

        observation = observations[0]
        description = f"""Apache Log4j2 is vulnerable to remote code execution through crafted JNDI lookup strings.

**Impact:** An unauthenticated attacker can execute arbitrary code on the affected system.

**Matched at:** {fixture[0]["matched-at"]}"""
        self.assertEqual("Apache Log4j2 Remote Code Injection (CVE-2021-44228)", observation.title)
        self.assertEqual("https://app.example.com:8443/api/login", observation.origin_endpoint_url)
        self.assertEqual(Severity.SEVERITY_CRITICAL, observation.parser_severity)
        self.assertEqual("CVE-2021-44228", observation.vulnerability_id)
        self.assertEqual("CVE-2021-44228", observation.scanner_observation_id)
        self.assertEqual(502, observation.cwe)
        self.assertEqual(
            "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H",
            observation.cvss3_vector,
        )
        self.assertFalse(observation.cvss4_vector)
        self.assertEqual(
            "Upgrade Apache Log4j2 to a supported fixed version and remove the vulnerable artifacts.",
            observation.recommendation,
        )
        self.assertEqual(description, observation.description)
        self.assertEqual(
            [
                "https://logging.apache.org/log4j/2.x/security.html",
                "https://www.cisa.gov/uscert/apache-log4j-vulnerability-guidance",
            ],
            observation.unsaved_references,
        )
        self.assertEqual("Result", observation.unsaved_evidences[0][0])
        self.assertEqual(fixture[0], loads(observation.unsaved_evidences[0][1]))

        self.assertEqual("Wappalyzer Technology Detection (tech-detect, nginx)", observations[1].title)
        self.assertEqual("Wappalyzer Technology Detection (tech-detect, php)", observations[2].title)
        self.assertEqual(Severity.SEVERITY_NONE, observations[1].parser_severity)
        self.assertEqual(Severity.SEVERITY_NONE, observations[2].parser_severity)
        self.assertEqual([], observations[1].unsaved_references)
        self.assertEqual([], observations[2].unsaved_references)

        observation = observations[3]
        self.assertEqual("dns://app.example.com", observation.origin_endpoint_url)
        self.assertEqual(["https://www.example.com/saas"], observation.unsaved_references)

        observation = observations[4]
        self.assertEqual("ssl://app.example.com:443", observation.origin_endpoint_url)
        self.assertEqual("Weak Cipher Suites Detection (weak-cipher-suites, tls-1.0)", observation.title)
        self.assertEqual(Severity.SEVERITY_LOW, observation.parser_severity)
        self.assertEqual(326, observation.cwe)
        self.assertEqual(["https://www.example.com/tls"], observation.unsaved_references)

        observation = observations[5]
        self.assertEqual("Oracle WebLogic Server - Remote Command Execution (CVE-2019-2725)", observation.title)
        self.assertEqual("CVE-2019-2725", observation.vulnerability_id)
        self.assertEqual("https://same-name.example.com/find", observation.origin_endpoint_url)

        observation = observations[6]
        self.assertEqual("Oracle WebLogic Server - Remote Command Execution (CVE-2019-2729)", observation.title)
        self.assertEqual("CVE-2019-2729", observation.vulnerability_id)
        self.assertEqual("https://same-name.example.com/find", observation.origin_endpoint_url)

        observation = observations[7]
        self.assertEqual("Random Query (random-query)", observation.title)
        self.assertEqual("https://query.example.com/detect", observation.origin_endpoint_url)
        self.assertEqual(
            [fixture[7]["matched-at"], fixture[8]["matched-at"]],
            [loads(evidence[1])["matched-at"] for evidence in observation.unsaved_evidences],
        )
        self.assertEqual(
            f"**Matched at:** {fixture[8]['matched-at']}, {fixture[7]['matched-at']}",
            observation.description,
        )

        observation = observations[8]
        self.assertEqual("Exposed Environment File (exposed-env-file)", observation.title)
        self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)
        self.assertEqual("CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N", observation.cvss4_vector)
        self.assertFalse(observation.cvss3_vector)
        self.assertEqual(200, observation.cwe)

        self.assertEqual("code://[2001:db8::1]", observations[9].origin_endpoint_url)
        self.assertEqual("code://[2001:db8::2]", observations[10].origin_endpoint_url)

        observation = observations[11]
        self.assertEqual("Config Secret (config-secret)", observation.title)
        self.assertEqual("", observation.origin_endpoint_url)
        self.assertEqual("src/config.js", observation.origin_source_file)
        self.assertEqual(12, observation.origin_source_line_start)

        observation = observations[12]
        self.assertEqual("TLS Version (tls-version)", observation.title)
        self.assertEqual("ssl://app.example.com", observation.origin_endpoint_url)
        self.assertEqual(
            ["TLSv1.2", "TLSv1.1"],
            [loads(evidence[1])["extracted-results"][0] for evidence in observation.unsaved_evidences],
        )
        self.assertEqual(["https://tls.example/"], observation.unsaved_references)

        self.assertEqual("SQL Injection (error-based-sql-injection, id)", observations[13].title)
        self.assertEqual("empty-name", observations[14].title)

        observation = observations[15]
        self.assertEqual("Multiple CVEs (multiple-cves)", observation.title)
        self.assertEqual("CVE-2024-0001", observation.vulnerability_id)
        self.assertEqual("", observation.vulnerability_id_aliases)
        self.assertEqual(
            "**Further CVEs:** CVE-2024-0002\n\n**Matched at:** https://app.example.com/multiple",
            observation.description,
        )

    def test_evidence_cap(self):
        template = {"template-id": "paths", "info": {"name": "Paths"}, "type": "http"}
        entries = [{**template, "matched-at": f"https://app.example.com/path?x={counter}"} for counter in range(1, 13)]
        observations, _ = NucleiParser().get_observations(entries, Product(name="product"), None)

        self.assertEqual(1, len(observations))
        self.assertEqual(10, len(observations[0].unsaved_evidences))
        self.assertEqual(
            "**Matched at:** " + ", ".join(sorted(entry["matched-at"] for entry in entries)),
            observations[0].description,
        )

    def test_endpoint_userinfo_is_removed(self):
        entry = {
            "template-id": "t",
            "info": {"name": "n"},
            "type": "http",
            "matched-at": "https://user:secret@app.example.com/login?x=1",
        }
        observations, _ = NucleiParser().get_observations([entry], Product(name="product"), None)

        self.assertEqual("https://app.example.com/login", observations[0].origin_endpoint_url)
        self.assertEqual("**Matched at:** https://app.example.com/login?x=1", observations[0].description)
        self.assertNotIn("user:secret@", observations[0].description)

    def test_matched_at_userinfo_with_underscore_host_is_removed(self):
        entry = {
            "template-id": "t",
            "info": {"name": "n"},
            "type": "http",
            "matched-at": "/http://user:pw@host_a/x",
        }
        observations, _ = NucleiParser().get_observations([entry], Product(name="product"), None)

        self.assertEqual("http://host_a/x", observations[0].origin_endpoint_url)
        self.assertEqual("**Matched at:** http://host_a/x", observations[0].description)
        self.assertNotIn("pw", observations[0].description)

    def test_file_results_with_different_source_lines_are_separate_observations(self):
        template = {"template-id": "file-result", "info": {"name": "File Result"}, "type": "file"}
        entries = [{**template, "matched-at": "/app/config.js", "matched-line": [line]} for line in (3, 9)]
        observations, _ = NucleiParser().get_observations(entries, Product(name="product"), None)

        self.assertEqual(2, len(observations))
        self.assertEqual([3, 9], [observation.origin_source_line_start for observation in observations])

    def test_fuzzing_position_is_title_qualifier(self):
        entry = {
            "template-id": "sqli",
            "info": {"name": "SQL Injection"},
            "type": "http",
            "matched-at": "https://app.example.com/api/items",
            "fuzzing_parameter": "id",
            "fuzzing_position": "query",
        }
        observations, _ = NucleiParser().get_observations([entry], Product(name="product"), None)

        self.assertEqual("SQL Injection (sqli, id, query)", observations[0].title)

    def test_url_with_underscore_host_is_stripped(self):
        entry = {
            "template-id": "t",
            "info": {"name": "n"},
            "type": "http",
            "url": "/http://host_a/",
        }
        observations, _ = NucleiParser().get_observations([entry], Product(name="product"), None)

        self.assertEqual("http://host_a/", observations[0].origin_endpoint_url)

    def test_block_scalars_are_stored_stripped(self):
        entry = {
            "template-id": "t",
            "info": {
                "name": "n",
                "description": "Description\n",
                "impact": "Impact\n",
                "remediation": "Remediation\n",
            },
        }
        observations, _ = NucleiParser().get_observations([entry], Product(name="product"), None)

        self.assertEqual("Description\n\n**Impact:** Impact", observations[0].description)
        self.assertEqual("Remediation", observations[0].recommendation)

    def test_endpoint_source_invalid_port(self):
        template = {"template-id": "t", "info": {"name": "n"}, "type": "http"}
        entries = [
            {**template, "matched-at": "http://example.com:70000/path"},
            {**template, "matched-at": "http://invalid.example.com:70000/path"},
        ]
        observations, _ = NucleiParser().get_observations(entries, Product(name="product"), None)

        self.assertEqual(1, len(observations))
        self.assertEqual("", observations[0].origin_endpoint_url)
        self.assertEqual(
            "**Matched at:** http://example.com:70000/path, http://invalid.example.com:70000/path",
            observations[0].description,
        )

    def test_cvss_vector_without_prefix_is_ignored(self):
        entry = {
            "template-id": "t",
            "info": {"name": "n", "classification": {"cvss-metrics": "AV:N/AC:L"}},
        }
        observations, _ = NucleiParser().get_observations([entry], Product(name="product"), None)

        self.assertFalse(observations[0].cvss3_vector)
        self.assertFalse(observations[0].cvss4_vector)

    def test_wrong_format(self):
        parser_instance = NucleiParser()
        sarif_data = {"runs": [{"tool": {"driver": {"name": "Nuclei"}}}], "results": []}

        self.assertFalse(parser_instance.check_format({}))
        self.assertFalse(parser_instance.check_format({"template-id": "t", "info": {"name": "n"}}))
        self.assertFalse(parser_instance.check_format([{"RuleID": "x"}]))
        self.assertFalse(parser_instance.check_format(sarif_data))
