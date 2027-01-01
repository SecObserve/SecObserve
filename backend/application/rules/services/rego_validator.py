import json
import logging
import re
import subprocess  # nosec B404
import sys

from django.conf import settings
from rest_framework.exceptions import ValidationError

logger = logging.getLogger("secobserve.rules")

# Limits the memory of a looping module as well, regopy does not start with a memory limit for the process
TIMEOUT_SECONDS = 3

# The rule is evaluated once with this observation, to find errors that are not detected when it is compiled
SAMPLE_OBSERVATION = {
    "title": "CVE-2024-0001",
    "description": "Description",
    "product_name": "Product",
    "branch_name": "main",
    "current_severity": "Critical",
    "current_status": "Open",
    "vulnerability_id": "CVE-2024-0001",
    "cve_found_in": "CISA KEV, Metasploit",
    "cvss3_score": 9.8,
    "epss_score": 97.5,
    "epss_percentile": 99.9,
    "origin_component_name": "component",
    "origin_component_version": "1.0.0",
    "origin_component_name_version": "component:1.0.0",
    "scanner": "Scanner",
}


def validate_rego_module(rego_module: str) -> None:
    # Some modules crash or block the process that evaluates them, this must not happen to the web server
    try:
        process = subprocess.run(  # nosec B603
            [sys.executable, "-m", "application.rules.services.rego_validator"],
            input=json.dumps(rego_module),
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
            check=False,
            cwd=settings.ROOT_DIR,
        )
    except subprocess.TimeoutExpired as e:
        raise ValidationError("The evaluation takes too long") from e

    if process.returncode == 0:
        return

    # Errors of the interpreter look like "(error 4:rule|<offset>|<length> (errormsg 15:<message>) ..."
    syntax_error = re.search(r"\(error \d+:rule\|(\d+)\|\d+\s+\(errormsg \d+:(.*)\)", process.stderr)
    if syntax_error:
        line = rego_module.encode()[: int(syntax_error.group(1))].count(b"\n") + 1
        raise ValidationError(f"Line {line}: {syntax_error.group(2)}")

    if "Rego expressions have no 'rule' element" in process.stderr:
        raise ValidationError('The package must be named "rule"')

    # The reason can be the environment instead of the module, e.g. if regopy cannot reserve its address space
    logger.warning("Rego validation failed with return code %s: %s", process.returncode, process.stderr)
    raise ValidationError(
        "The module cannot be evaluated, check for unknown functions, recursion or conflicting values"
    )


if __name__ == "__main__":
    from regopy import Input

    from application.rules.services.rego_interpreter import RegoInterpreter

    # An exception ends the process with its traceback on stderr, which is read by validate_rego_module
    RegoInterpreter(json.load(sys.stdin)).query(Input(SAMPLE_OBSERVATION))
