from json import load
from os import path

from rest_framework.exceptions import ValidationError

from application.core.models import Product
from application.core.types import Severity
from application.import_observations.parsers.betterleaks.parser import BetterleaksParser
from application.import_observations.services.parser_detector import detect_parser
from unittests.base_test_case import ParserTestCase


class TestBetterleaksParser(ParserTestCase):
    def test_betterleaks_dir(self):
        with open(path.dirname(__file__) + "/files/betterleaks.dir.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("Betterleaks", parser.name)
            self.assertIsInstance(parser_instance, BetterleaksParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("Betterleaks", scanner)
            self.assertEqual(4, len(observations))

            observation = observations[0]
            self.assertEqual("generic-api-key", observation.title)
            description = """Detected a Generic API Key, potentially exposing access to various services and sensitive operations.

**Match:** `DJANGO_SECRET_KEY=REDACTED`"""
            self.assertEqual(description, observation.description)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)

            self.assertEqual("backend/bin/run_pylint.sh", observation.origin_source_file)
            self.assertEqual(18, observation.origin_source_line_start)
            self.assertEqual(18, observation.origin_source_line_end)

            self.assertEqual("Entry", observation.unsaved_evidences[0][0])
            self.assertIn(
                '"Entropy": 5.152115',
                observation.unsaved_evidences[0][1],
            )

    def test_betterleaks_git(self):
        with open(path.dirname(__file__) + "/files/betterleaks.git.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("Betterleaks", parser.name)
            self.assertIsInstance(parser_instance, BetterleaksParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("Betterleaks", scanner)
            self.assertEqual(4, len(observations))

            observation = observations[0]
            self.assertEqual("generic-api-key", observation.title)
            description = """Detected a Generic API Key, potentially exposing access to various services and sensitive operations.

**Match:** `DJANGO_SECRET_KEY=REDACTED`

**Commit hash:** 66122e6cbd0b7a7afaac29429da62bc63ee846ea

**Commit date:** 2023-04-11T17:55:00Z

**Commit message:** chore: code quality with pylint (#105)"""
            self.assertEqual(description, observation.description)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)

            self.assertEqual("backend/bin/run_pylint.sh", observation.origin_source_file)
            self.assertEqual(18, observation.origin_source_line_start)
            self.assertEqual(18, observation.origin_source_line_end)
            self.assertEqual(
                "https://github.com/SecObserve/SecObserve/blob/66122e6cbd0b7a7afaac29429da62bc63ee846ea/backend/bin/run_pylint.sh#L18",
                observation.origin_source_file_link,
            )

            self.assertEqual("Entry", observation.unsaved_evidences[0][0])
            self.assertIn(
                '"Entropy": 5.152115',
                observation.unsaved_evidences[0][1],
            )

    def test_betterleaks_2(self):
        with open(path.dirname(__file__) + "/files/betterleaks_2.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("Betterleaks", parser.name)
            self.assertIsInstance(parser_instance, BetterleaksParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("Betterleaks", scanner)
            self.assertEqual(2, len(observations))

            observation = observations[0]
            self.assertEqual("generic-api-key", observation.title)
            description = """Detected a Generic API Key, potentially exposing access to various services and sensitive operations.

**Match:** `SECRET_KEY=REDACTED`

**Confidence:** low"""
            self.assertEqual(description, observation.description)
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)

            self.assertEqual("backend/bin/run_pylint.sh", observation.origin_source_file)
            self.assertEqual(18, observation.origin_source_line_start)
            self.assertEqual(18, observation.origin_source_line_end)
            self.assertIsNone(observation.origin_source_file_link)

            self.assertEqual("Entry", observation.unsaved_evidences[0][0])
            self.assertIn('"entropy": 5.15', observation.unsaved_evidences[0][1])

            observation = observations[1]
            self.assertEqual("generic-password", observation.title)
            description = """Detected a potential hardcoded password literal, which may expose account credentials.

**Match:** `PASSWORD='REDACTED'`

**Confidence:** medium

**Validation status:** valid

**Severity:** high

**Commit hash:** 66122e6cbd0b7a7afaac29429da62bc63ee846ea

**Commit date:** 2023-04-11T17:55:00Z

**Commit message:** chore: code quality with pylint (#105)..."""
            self.assertEqual(description, observation.description)
            self.assertEqual("backend/bin/run_pylint.sh", observation.origin_source_file)
            self.assertEqual(Severity.SEVERITY_HIGH, observation.parser_severity)
            self.assertEqual(6, observation.origin_source_line_start)
            self.assertEqual(
                "https://github.com/SecObserve/SecObserve/blob/66122e6cbd0b7a7afaac29429da62bc63ee846ea/backend/bin/run_pylint.sh#L6",
                observation.origin_source_file_link,
            )

            evidence = observation.unsaved_evidences[0][1]
            self.assertIn('"captures": {"password": "REDACTED", "token": "REDACTED"}', evidence)
            self.assertIn('"full": "_USER=REDACTED", "value": "REDACTED"', evidence)
            for secret in ("secret-1", "example-capture-2", "example-component-3"):
                self.assertNotIn(secret, evidence)

    def test_betterleaks_2_unknown_severity(self):
        finding = {
            "rule_id": "github-pat",
            "description": "GitHub token",
            "confidence": "",
            "match": {"full": "REDACTED", "value": "REDACTED"},
            "location": {},
            "analysis": {"status": "invalid", "severity": "unknown"},
        }

        observations, _ = BetterleaksParser().get_observations({"findings": [finding]}, Product(name="product"), None)

        self.assertEqual(Severity.SEVERITY_MEDIUM, observations[0].parser_severity)
        self.assertEqual(
            "GitHub token\n\n**Match:** `REDACTED`\n\n**Validation status:** invalid\n\n**Severity:** unknown",
            observations[0].description,
        )

    def test_betterleaks_2_no_findings(self):
        parser = BetterleaksParser()
        data = {"schema_version": "1", "findings": [], "scan": {"betterleaks_version": "2.0.3"}}

        self.assertTrue(parser.check_format(data))
        self.assertEqual(([], "Betterleaks"), parser.get_observations(data, Product(name="product"), None))

        self.assertFalse(parser.check_format({"findings": []}))
        self.assertFalse(parser.check_format({"findings": [], "scan": {}}))

    def test_betterleaks_2_incomplete_scan(self):
        data = {"findings": [], "scan": {"state": "incomplete", "betterleaks_version": "2.0.3"}}

        with self.assertRaises(ValidationError) as e:
            BetterleaksParser().get_observations(data, Product(name="product"), None)

        self.assertIn("Betterleaks scan is incomplete", str(e.exception))
