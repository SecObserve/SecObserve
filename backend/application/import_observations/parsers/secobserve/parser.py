from json import dumps
from typing import Any, Optional

from rest_framework.exceptions import ValidationError

from application.core.models import Branch, Observation, Product
from application.import_observations.parsers.base_parser import (
    BaseFileParser,
    BaseParser,
)
from application.import_observations.types import Parser_Filetype, Parser_Type


class SecObserveParser(BaseParser, BaseFileParser):
    @classmethod
    def get_name(cls) -> str:
        return "SecObserve"

    @classmethod
    def get_filetype(cls) -> str:
        return Parser_Filetype.FILETYPE_JSON

    @classmethod
    def get_type(cls) -> str:
        return Parser_Type.TYPE_OTHER

    def check_format(self, data: Any) -> bool:
        if isinstance(data, dict) and data.get("format") == "SecObserve":
            return True
        return False

    def get_observations(self, data: dict, product: Product, branch: Optional[Branch]) -> tuple[list[Observation], str]:
        observations: list[Observation] = []

        for number, uploaded_observation in enumerate(data.get("observations", []), start=1):
            if uploaded_observation.get("title") is None:
                raise ValidationError(f"Observation {number} has no title")

            observation = Observation(
                title=self._get_text(uploaded_observation, "title"),
                description=self._get_text(uploaded_observation, "description"),
                recommendation=self._get_text(uploaded_observation, "recommendation"),
                parser_severity=self._get_text(uploaded_observation, "parser_severity"),
                scanner_observation_id=self._get_text(uploaded_observation, "scanner_observation_id"),
                vulnerability_id=self._get_text(uploaded_observation, "vulnerability_id"),
                origin_component_name=self._get_text(uploaded_observation, "origin_component_name"),
                origin_component_version=self._get_text(uploaded_observation, "origin_component_version"),
                origin_component_name_version=self._get_text(uploaded_observation, "origin_component_name_version"),
                origin_component_purl=self._get_text(uploaded_observation, "origin_component_purl"),
                origin_component_cpe=self._get_text(uploaded_observation, "origin_component_cpe"),
                origin_docker_image_name=self._get_text(uploaded_observation, "origin_docker_image_name"),
                origin_docker_image_tag=self._get_text(uploaded_observation, "origin_docker_image_tag"),
                origin_docker_image_name_tag=self._get_text(uploaded_observation, "origin_docker_image_name_tag"),
                origin_endpoint_url=self._get_text(uploaded_observation, "origin_endpoint_url"),
                origin_source_file=self._get_text(uploaded_observation, "origin_source_file"),
                origin_source_line_start=self.get_int_or_none(uploaded_observation.get("origin_source_line_start")),
                origin_source_line_end=self.get_int_or_none(uploaded_observation.get("origin_source_line_end")),
                cvss3_score=uploaded_observation.get("cvss3_score"),
                cvss3_vector=self._get_text(uploaded_observation, "cvss3_vector"),
                cwe=uploaded_observation.get("cwe"),
                scanner=self._get_text(uploaded_observation, "scanner"),
            )
            references = uploaded_observation.get("references")
            if not isinstance(references, list):
                references = [references]
            references = [uploaded_observation.get("reference"), *references]
            unique_references = list(dict.fromkeys(ref for ref in references if isinstance(ref, str) and ref))
            observation.unsaved_references = unique_references
            observation.unsaved_evidences.append(["Observation", dumps(uploaded_observation)])
            observations.append(observation)

        scanner = (observations[0].scanner if observations else None) or self.get_name()
        return observations, scanner

    def _get_text(self, uploaded_observation: dict, key: str) -> str:
        # The files are often written by own scripts, which deliver e.g. versions as numbers
        value = uploaded_observation.get(key)
        return "" if value is None else str(value)
