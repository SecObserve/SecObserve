from ipaddress import IPv6Address, ip_address
from json import dumps
from typing import Any, Optional
from urllib.parse import urlparse, urlsplit

from application.core.models import Branch, Observation, Product
from application.core.types import Severity
from application.import_observations.parsers.base_parser import (
    BaseFileParser,
    BaseParser,
)
from application.import_observations.types import Parser_Filetype, Parser_Type


class NucleiParser(BaseParser, BaseFileParser):
    @classmethod
    def get_name(cls) -> str:
        return "Nuclei"

    @classmethod
    def get_filetype(cls) -> str:
        return Parser_Filetype.FILETYPE_JSON

    @classmethod
    def get_type(cls) -> str:
        return Parser_Type.TYPE_DAST

    def check_format(self, data: Any) -> bool:
        if data == []:
            return True
        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            return False

        result = data[0]
        return bool(result.get("template-id")) and isinstance(result.get("info"), dict)

    def get_observations(self, data: Any, product: Product, branch: Optional[Branch]) -> tuple[list[Observation], str]:
        observations = []
        result_groups = self._get_result_groups(data)

        for result_group in result_groups.values():
            observations.append(self._create_observation(result_group))

        return observations, self.get_name()

    def _get_result_groups(self, data: Any) -> dict[tuple[str, Optional[int]], list[dict]]:
        result_groups: dict[tuple[str, Optional[int]], list[dict]] = {}

        for entry in data if isinstance(data, list) else []:
            if not isinstance(entry, dict):
                continue
            if entry.get("matcher-status") is False:
                continue

            title = self._get_title(entry)
            source_file = self._get_source_file(entry)
            identity = (
                f"{title}|{self._get_endpoint_url(entry)}|{source_file}".casefold(),
                self._get_source_line_start(entry) if source_file else None,
            )
            result_groups.setdefault(identity, []).append(entry)

        return result_groups

    def _create_observation(self, result_group: list[dict]) -> Observation:
        entry = result_group[0]
        title = self._get_title(entry)
        info = self._get_info(entry)
        classification = self._get_classification(info)

        cve_ids = list(dict.fromkeys(cve_id.upper() for cve_id in self._get_values(classification.get("cve-id"))))
        cwe_ids = self._get_values(classification.get("cwe-id"))
        cwe_id = cwe_ids[0] if cwe_ids else ""
        if cwe_id.lower().startswith("cwe-"):
            cwe_id = cwe_id[4:]
        cvss_metrics = self._get_string(classification.get("cvss-metrics"))

        matched_at_values = sorted(
            {self._remove_user_info(self._get_string(result.get("matched-at"))) for result in result_group} - {""}
        )
        impact = self._get_string(info.get("impact"))
        description_parts = [
            self._get_string(info.get("description")),
            f"**Impact:** {impact}" if impact else "",
            f"**Further CVEs:** {', '.join(cve_ids[1:])}" if cve_ids[1:] else "",
            f"**Matched at:** {', '.join(matched_at_values)}" if matched_at_values else "",
        ]

        observation = Observation(
            title=title,
            description="\n\n".join(part for part in description_parts if part),
            recommendation=self._get_string(info.get("remediation")),
            parser_severity=self._get_severity(self._get_string(info.get("severity"))),
            origin_endpoint_url=self._get_endpoint_url(entry),
            vulnerability_id=cve_ids[0] if cve_ids else "",
            cwe=self.get_int_or_none(cwe_id),
            cvss3_vector=self._get_cvss_vector(cvss_metrics, "3"),
            cvss4_vector=self._get_cvss_vector(cvss_metrics, "4"),
            scanner_observation_id=self._get_string(entry.get("template-id")),
            scanner=self.get_name(),
            origin_source_file=self._get_source_file(entry),
            origin_source_line_start=self._get_source_line_start(entry) if self._get_source_file(entry) else None,
        )
        observation.unsaved_references = self._get_references(info.get("reference"))
        # shortcut: one template can match hundreds of URLs on one path; raise or drop the cap if users miss evidence
        observation.unsaved_evidences = [["Result", dumps(result)] for result in result_group[:10]]

        return observation

    def _get_title(self, entry: dict) -> str:
        template_id = self._get_string(entry.get("template-id"))
        name = self._get_string(self._get_info(entry).get("name")) or template_id
        qualifiers = [
            qualifier
            for qualifier in (
                template_id if template_id.casefold() != name.casefold() else "",
                self._get_string(entry.get("matcher-name")) or self._get_string(entry.get("extractor-name")),
                self._get_string(entry.get("fuzzing_parameter")),
                self._get_string(entry.get("fuzzing_position")),
            )
            if qualifier
        ]

        return f"{name} ({', '.join(qualifiers)})" if qualifiers else name

    def _get_info(self, entry: dict) -> dict:
        info = entry.get("info", {})
        return info if isinstance(info, dict) else {}

    def _get_classification(self, info: dict) -> dict:
        classification = info.get("classification", {})
        return classification if isinstance(classification, dict) else {}

    def _get_source_file(self, entry: dict) -> str:
        matched_at = self._get_string(entry.get("matched-at"))
        return matched_at if self._get_string(entry.get("type")) == "file" else ""

    def _get_endpoint_url(self, entry: dict) -> str:
        selected_type = self._get_string(entry.get("type"))
        if selected_type == "file":
            return ""

        value = (
            self._get_string(entry.get("matched-at"))
            or self._get_string(entry.get("url"))
            or self._get_string(entry.get("host"))
        )
        try:
            if "://" in value:
                value = self._remove_user_info(value)
                # The query often holds random values, e.g. interactsh hosts, which would change the identity;
                # random values in the path, e.g. {{randstr}} file names, still change the identity
                value = urlsplit(value)._replace(query="", fragment="").geturl()
            elif value and selected_type:
                try:
                    if isinstance(ip_address(value), IPv6Address):
                        value = f"[{value}]"
                except ValueError:
                    pass
                value = f"{selected_type}://{value}"
            _ = urlparse(value).port  # raises ValueError for an invalid port
        except ValueError:
            return ""

        return value

    def _remove_user_info(self, value: str) -> str:
        if "://" not in value:
            return value
        try:
            split_result = urlsplit(value)
        except ValueError:
            return value
        return split_result._replace(netloc=split_result.netloc.rpartition("@")[2]).geturl()

    def _get_source_line_start(self, entry: dict) -> Optional[int]:
        matched_line = entry.get("matched-line")
        if isinstance(matched_line, list) and matched_line and isinstance(matched_line[0], int):
            return matched_line[0]
        return None

    def _get_string(self, value: Any) -> str:
        return value if isinstance(value, str) else ""

    def _get_cvss_vector(self, cvss_metrics: str, version: str) -> str:
        if cvss_metrics.startswith(f"CVSS:{version}."):
            return cvss_metrics
        return ""

    def _get_severity(self, severity: str) -> str:
        severities = {
            "critical": Severity.SEVERITY_CRITICAL,
            "high": Severity.SEVERITY_HIGH,
            "medium": Severity.SEVERITY_MEDIUM,
            "low": Severity.SEVERITY_LOW,
            "info": Severity.SEVERITY_NONE,
        }
        return severities.get(severity.lower(), Severity.SEVERITY_UNKNOWN)

    def _get_values(self, value: Any) -> list[str]:
        if isinstance(value, list):
            return [item for item in value if isinstance(item, str) and item.strip()]
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return []

    def _get_references(self, value: Any) -> list[str]:
        if isinstance(value, list):
            return [item for item in value if isinstance(item, str) and item.strip()]
        if isinstance(value, str):
            return [value.strip()] if value.strip() else []
        return []
