import csv
import logging
from collections.abc import Iterator
from typing import Any, Optional

import requests
from cvss import CVSS3, CVSS4
from cvss.exceptions import CVSSError
from django.db import transaction
from django.utils import timezone

from application.commons.models import Settings
from application.commons.services.offline_data import get_offline_data_path
from application.core.models import Observation, Product
from application.core.services.observation import (
    get_current_severity,
    get_field_values,
)
from application.core.services.observation_log import create_observation_log
from application.core.types import Assessment_Status, Observation_Log_Comment, Severity
from application.epss.models import Exploit_Information
from application.epss.queries.exploit_information import (
    get_exploit_information_by_cve,
    get_exploit_information_by_cves,
)
from application.epss.services.epss import batched_cve_observations

logger = logging.getLogger("secobserve.epss")

# Fields read and written by apply_exploit_information(), including get_current_severity(), and the product to mark
EXPLOIT_INFORMATION_FIELDS = (
    "product",
    "vulnerability_id",
    "cvss3_score",
    "cvss3_vector",
    "cvss4_score",
    "cvss4_vector",
    "cve_found_in",
    "current_severity",
    "numerical_severity",
    "parser_severity",
    "rule_severity",
    "rule_rego_severity",
    "assessment_severity",
)


def import_cvss_bt() -> tuple[str, list[int]]:
    reader = csv.reader(_get_lines(), delimiter=",", quotechar='"')

    first_row = True
    counter = 0
    exploit_information_list = []
    num_exploit_informations = 0

    settings = Settings.load()

    # A broken or truncated file must not leave the exploit information deleted or only partly imported
    with transaction.atomic():
        for row in reader:
            if first_row:
                if not _check_first_row(row):
                    return "Error: First row of cvss-bt CSV is not valid.", []

                Exploit_Information.objects.all().delete()

                first_row = False
                continue

            if len(row) < 17:
                logger.warning("Row has less than 17 elements: %s", row)
                continue

            cve = row[0]
            cve_year = _get_year_from_cve(cve)
            if cve_year is None:
                continue
            current_year = timezone.now().year
            if cve_year <= current_year - settings.exploit_information_max_age_years:
                continue

            exploit_information = Exploit_Information(
                cve=cve,
                base_cvss_vector=row[7],
                cisa_kev=row[11].lower() == "true",
                vulncheck_kev=row[12].lower() == "true",
                exploitdb=row[13].lower() == "true",
                metasploit=row[14].lower() == "true",
                nuclei=row[15].lower() == "true",
                poc_github=row[16].lower() == "true",
            )
            num_exploit_informations += 1
            exploit_information_list.append(exploit_information)
            counter += 1
            if counter == 1000:
                Exploit_Information.objects.bulk_create(exploit_information_list)
                counter = 0
                exploit_information_list = []

        if exploit_information_list:
            Exploit_Information.objects.bulk_create(exploit_information_list)

    changed = apply_exploit_information_observations(settings)

    return (
        f"Imported {num_exploit_informations} exploit information entries.\n"
        + f"Applied exploit information to {len(changed)} observations."
    ), changed


def _get_lines() -> Iterator[str]:
    path = get_offline_data_path("cvss-bt.csv")
    if path:
        with open(path, encoding="utf-8", newline="") as file:
            yield from file
        return

    response = requests.get(  # nosec B113
        # This is a false positive, there is a timeout of 5 minutes
        # cvss-bt publishes its CSV in daily releases only, this URL redirects to the asset of the latest release
        "https://github.com/t0sche/cvss-bt/releases/latest/download/cvss-bt.csv",
        timeout=5 * 60,
        stream=True,
    )
    response.raise_for_status()
    yield from (line.decode("utf-8") for line in response.iter_lines())


def _check_first_row(row: list[str]) -> bool:
    if len(row) < 17:
        logger.error("First row has less than 17 elements: %s", row)
        return False

    errors = []
    if row[0] != "cve":
        errors.append("First element of first row is not 'cve'")
    if row[7] != "base_vector":
        errors.append("Eigth element of first row is not 'base_vector'")
    if row[11] != "cisa_kev":
        errors.append("Twelfth element of first row is not 'cisa_kev'")
    if row[12] != "vulncheck_kev":
        errors.append("Thirteenth element of first row is not 'vulncheck_kev'")
    if row[13] != "exploitdb":
        errors.append("Fourteenth element of first row is not 'exploitdb'")
    if row[14] != "metasploit":
        errors.append("Fifteenth element of first row is not 'metasploit'")
    if row[15] != "nuclei":
        errors.append("Sixteenth element of first row is not 'nuclei'")
    if row[16] != "poc_github":
        errors.append("Seventeenth element of first row is not 'poc_github'")

    if errors:
        logger.error("%s: %s", ", ".join(errors), row)
        return False

    return True


def _get_year_from_cve(cve: str) -> Optional[int]:
    if not cve.startswith("CVE-"):
        return None
    cve_parts = cve.split("-")
    if len(cve_parts) != 3:
        return None
    cve_year = cve.split("-")[1]
    if not cve_year.isdigit():
        return None
    return int(cve_year)


def apply_exploit_information_observations(settings: Settings) -> list[int]:
    changed: list[int] = []

    for observations in batched_cve_observations(EXPLOIT_INFORMATION_FIELDS):
        exploit_informations = get_exploit_information_by_cves(
            observation.vulnerability_id for observation in observations
        )
        updates = []
        severity_changed = []
        for observation in observations:
            previous_severity = observation.current_severity
            if apply_exploit_information(observation, settings, exploit_informations):
                updates.append(observation)
                if observation.current_severity != previous_severity:
                    severity_changed.append(observation.pk)
        changed += [observation.pk for observation in updates]

        Observation.objects.bulk_update(
            updates,
            [
                "cvss3_score",
                "cvss3_vector",
                "cvss4_score",
                "cvss4_vector",
                "cve_found_in",
                "current_severity",
                "numerical_severity",
            ],
        )
        # bulk_update bypasses the observation log, which marks the product as changed
        Product.objects.filter(pk__in={observation.product_id for observation in updates}).update(
            last_observation_change=timezone.now()
        )

        # The observations have been loaded with only a few fields, the log needs complete ones.
        # Severity changes are rare, an empty list runs no query.
        for observation in Observation.objects.filter(pk__in=severity_changed).select_related("product"):
            write_exploit_information_log(observation, get_field_values(observation))

    return changed


def write_exploit_information_log(observation: Observation, values_before: dict[str, Any]) -> None:
    create_observation_log(
        observation=observation,
        severity=observation.current_severity,
        status="",
        priority=None,
        priority_changed=False,
        comment=Observation_Log_Comment.COMMENT_CVSS_UPDATED_BY_CVSS_BT,
        vex_justification="",
        vex_remediations=None,
        assessment_status=Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED,
        risk_acceptance_expiry_date=None,
        values_before=values_before,
    )


def apply_exploit_information(
    observation: Observation,
    settings: Settings,
    exploit_informations: Optional[dict[str, Exploit_Information]] = None,
) -> bool:
    if not observation.vulnerability_id.startswith("CVE-"):
        return False

    if settings.feature_exploit_information:  # pylint: disable=no-else-return
        # else shall stay for clarity and just in case a return would be forgotten
        if exploit_informations is None:
            exploit_information = get_exploit_information_by_cve(observation.vulnerability_id)
        else:
            exploit_information = exploit_informations.get(observation.vulnerability_id)
        if not exploit_information:
            return False

        cvss3_vector_before = observation.cvss3_vector
        cvss4_vector_before = observation.cvss4_vector
        cve_found_in_before = observation.cve_found_in

        _add_cvss_vector(observation, exploit_information)
        _add_cve_found_in(observation, exploit_information)

        if (
            observation.cvss3_vector != cvss3_vector_before  # pylint: disable=too-many-boolean-expressions
            or observation.cvss4_vector != cvss4_vector_before
            or observation.cve_found_in != cve_found_in_before
            or (
                (observation.cvss3_vector or observation.cvss4_vector)
                and observation.current_severity == Severity.SEVERITY_UNKNOWN
            )
        ):
            observation.current_severity = get_current_severity(observation)
            # bulk_update bypasses the pre_save signal, which would set it from the current severity
            observation.numerical_severity = Severity.NUMERICAL_SEVERITIES[observation.current_severity]
            return True

        return False
    else:
        if observation.cve_found_in:
            observation.cve_found_in = ""
            return True

        return False


def _add_cvss_vector(observation: Observation, exploit_information: Exploit_Information) -> None:
    # A vector from cvss-bt only complements observations without any CVSS vector
    if observation.cvss3_vector or observation.cvss4_vector:
        return

    if exploit_information.base_cvss_vector.startswith("CVSS:3"):
        try:
            cvss = CVSS3(exploit_information.base_cvss_vector)
            observation.cvss3_vector = exploit_information.base_cvss_vector
            observation.cvss3_score = cvss.base_score
        except CVSSError:
            pass
    elif exploit_information.base_cvss_vector.startswith("CVSS:4"):
        try:
            cvss = CVSS4(exploit_information.base_cvss_vector)
            observation.cvss4_vector = exploit_information.base_cvss_vector
            observation.cvss4_score = cvss.base_score
        except CVSSError:
            pass


def _add_cve_found_in(observation: Observation, exploit_information: Exploit_Information) -> None:
    cve_found_in = []
    if exploit_information.cisa_kev:
        cve_found_in.append("CISA KEV")
    if exploit_information.exploitdb:
        cve_found_in.append("Exploit-DB")
    if exploit_information.metasploit:
        cve_found_in.append("Metasploit")
    if exploit_information.nuclei:
        cve_found_in.append("Nuclei")
    if exploit_information.poc_github:
        cve_found_in.append("PoC GitHub")
    if exploit_information.vulncheck_kev:
        cve_found_in.append("VulnCheck KEV")
    observation.cve_found_in = ", ".join(cve_found_in)
