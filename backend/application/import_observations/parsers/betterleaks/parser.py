from json import dumps
from typing import Any, Optional

from rest_framework.exceptions import ValidationError

from application.core.models import Branch, Observation, Product
from application.core.types import Severity
from application.import_observations.parsers.base_parser import (
    BaseFileParser,
    BaseParser,
)
from application.import_observations.types import Parser_Filetype, Parser_Type


class BetterleaksParser(BaseParser, BaseFileParser):
    @classmethod
    def get_name(cls) -> str:
        return "Betterleaks"

    @classmethod
    def get_filetype(cls) -> str:
        return Parser_Filetype.FILETYPE_JSON

    @classmethod
    def get_type(cls) -> str:
        return Parser_Type.TYPE_SECRETS

    def check_format(self, data: Any) -> bool:
        if data == []:
            return True

        # Format since Betterleaks 2.0
        if isinstance(data, dict):
            scan = data.get("scan")
            return isinstance(data.get("findings"), list) and isinstance(scan, dict) and "betterleaks_version" in scan

        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            return False

        if data[0].get("RuleID") and data[0].get("Match") and data[0].get("Secret"):
            return True

        return False

    def get_observations(  # pylint: disable=too-many-locals
        self, data: dict | list, product: Product, branch: Optional[Branch]
    ) -> tuple[list[Observation], str]:
        # Observations missing in an incomplete scan would be set to resolved
        if isinstance(data, dict) and data.get("scan", {}).get("state") == "incomplete":
            raise ValidationError("Betterleaks scan is incomplete, the report cannot be imported")

        observations = []

        for finding in data["findings"] if isinstance(data, dict) else data:
            entry: Any = self._convert_finding(finding) if isinstance(data, dict) else finding
            secrets = sorted(self._get_secrets(finding), key=len, reverse=True)

            rule_id = entry.get("RuleID")
            description = entry.get("Description")
            start_line = entry.get("StartLine")
            end_line = entry.get("EndLine")
            match = entry.get("Match")
            confidence = entry.get("Confidence")
            validation_status = entry.get("ValidationStatus")
            severity = entry.get("Severity")
            file = entry.get("File")

            url = entry.get("Attributes", {}).get("url")
            commit = entry.get("Attributes", {}).get("git.sha")
            date = entry.get("Attributes", {}).get("git.date")
            message = entry.get("Attributes", {}).get("git.message")

            if match:
                description += f"\n\n**Match:** `{self._redact(match, secrets)}`"

            if confidence:
                description += f"\n\n**Confidence:** {confidence}"

            if validation_status:
                description += f"\n\n**Validation status:** {validation_status}"

            if severity:
                description += f"\n\n**Severity:** {severity}"

            if commit:
                description += f"\n\n**Commit hash:** {commit}"
                if date:
                    description += f"\n\n**Commit date:** {date}"
                if message:
                    if message.find("\n") >= 0:
                        message = message.split("\n")[0] + " ..."
                    description += f"\n\n**Commit message:** {self._redact(message, secrets)}"

            observation = Observation(
                title=rule_id,
                parser_severity=Severity.SEVERITY_HIGH if severity == "high" else Severity.SEVERITY_MEDIUM,
                description=description,
                origin_source_file=file,
                origin_source_line_start=self.get_int_or_none(start_line),
                origin_source_line_end=self.get_int_or_none(end_line),
                origin_source_file_link=url,
            )

            evidence = []
            evidence.append("Entry")

            # The secrets have to be escaped in the same way as in the JSON string
            evidence.append(self._redact(dumps(finding), [dumps(secret)[1:-1] for secret in secrets]))

            observation.unsaved_evidences.append(evidence)

            observations.append(observation)

        return observations, self.get_name()

    def _convert_finding(self, finding: dict) -> dict:
        """Converts a finding of Betterleaks 2.x to the field names of Betterleaks 1.x"""
        match = finding.get("match", {})
        location = finding.get("location", {})
        analysis = finding.get("analysis", {})
        return {
            "RuleID": finding.get("rule_id"),
            "Description": finding.get("description"),
            "Confidence": finding.get("confidence"),
            "ValidationStatus": analysis.get("status"),
            "Severity": analysis.get("severity"),
            "StartLine": location.get("start_line"),
            "EndLine": location.get("end_line"),
            "Match": match.get("full"),
            # Betterleaks 1.x doesn't write the leading "./", the identity hash must not change with the new format
            "File": location.get("path", "").removeprefix("./"),
            "Attributes": finding.get("attributes", {}),
        }

    def _get_secrets(self, data: Any) -> set[str]:
        """Gets the secrets of a finding including its captures and components, for Betterleaks 1.x and 2.x"""
        secrets: set[str] = set()
        if isinstance(data, list):
            for item in data:
                secrets |= self._get_secrets(item)
        elif isinstance(data, dict):
            for key, value in data.items():
                if key in ("Secret", "value") and isinstance(value, str):
                    secrets.add(value)
                elif key in ("CaptureGroups", "captures"):
                    secrets.update(value.values())
                else:
                    secrets |= self._get_secrets(value)
        return secrets - {""}

    def _redact(self, text: str, secrets: list[str]) -> str:
        for secret in secrets:
            text = text.replace(secret, "REDACTED")
        return text
