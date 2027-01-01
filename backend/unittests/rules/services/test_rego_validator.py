from subprocess import CompletedProcess, TimeoutExpired
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from application.rules.services.rego_validator import validate_rego_module

NOT_EVALUATED = "The module cannot be evaluated, check for unknown functions, recursion or conflicting values"

VALID_MODULE = """package rule

# Helper, handles missing values as well
low_epss if input.epss_percentile < 95
low_epss if not input.epss_percentile

exploit_sources := ["Exploit-DB", "Metasploit"]

priority := 4 if {
	input.current_severity == "Critical"
	low_epss
}

priority := 1 if {
	some source in exploit_sources
	contains(input.cve_found_in, source)
}

status := "In review" if priority <= 4
"""


class TestValidateRegoModule(SimpleTestCase):
    def _error(self, rego_module: str) -> str:
        with self.assertRaises(ValidationError) as e:
            validate_rego_module(rego_module)
        return str(e.exception.detail[0])

    def test_valid_module(self) -> None:
        validate_rego_module(VALID_MODULE)

    def test_syntax_error(self) -> None:
        self.assertEqual("Line 3: Invalid literal", self._error("package rule\n\npriority := 1 iff input.title"))

    def test_syntax_error_line_after_multibyte_characters(self) -> None:
        rego_module = "package rule\n# äöüäöüäöüäöü\n\npriority := 1 iff input.title\n\n# end\n# end\n"
        self.assertEqual("Line 4: Invalid literal", self._error(rego_module))

    def test_wrong_package(self) -> None:
        self.assertEqual('The package must be named "rule"', self._error("package other\n\npriority := 1"))

    def test_not_evaluated(self) -> None:
        for name, rules in {
            "unknown function": "priority := 1 if unknown(input.title)",
            "conflicting values": "priority := 1 if input.title\npriority := 2 if input.title",
            "duplicate default, can crash the process": "default priority := 1\ndefault priority := 2",
        }.items():
            with self.subTest(name):
                self.assertEqual(NOT_EVALUATED, self._error(f"package rule\n\n{rules}"))

    @patch("application.rules.services.rego_validator.subprocess.run")
    def test_crash(self, mock_run) -> None:
        mock_run.return_value = CompletedProcess([], returncode=-6, stdout="", stderr="Failed to initialise snmalloc")
        with self.assertLogs("secobserve.rules", level="WARNING") as logs:
            self.assertEqual(NOT_EVALUATED, self._error("package rule"))
        self.assertIn("return code -6: Failed to initialise snmalloc", logs.output[0])

    @patch("application.rules.services.rego_validator.subprocess.run", side_effect=TimeoutExpired([], 10))
    def test_timeout(self, _mock_run) -> None:
        self.assertEqual("The evaluation takes too long", self._error("package rule"))
