from dataclasses import dataclass
from typing import Any, Callable

from django.core.exceptions import SuspiciousFileOperation
from django.db.models.query import QuerySet
from django.http import FileResponse, QueryDict
from django.utils.http import content_disposition_header
from django.utils.text import get_valid_filename
from django_filters import FilterSet
from rest_framework.exceptions import ValidationError

from application.commons.services.export import (
    ExportColumn,
    excel_response,
    select_columns,
)
from application.core.api.filters import ObservationFilter
from application.core.queries.observation import get_observations
from application.core.services import export_observations
from application.licenses.api.filters import LicenseComponentFilter
from application.licenses.queries.license_component import get_license_components
from application.licenses.services import export_license_components
from application.reports.models import Report
from application.reports.types import Report_Entity, Report_Format


@dataclass(frozen=True)
class _Entity:
    # Queryset with the authorization of the current user
    queryset: Callable[[], QuerySet]
    filterset: type[FilterSet]
    columns: list[ExportColumn]
    export_excel: Callable[[QuerySet, list[str]], Any]
    export_csv: Callable[[QuerySet, list[str]], FileResponse]


_ENTITIES = {
    Report_Entity.ENTITY_OBSERVATIONS: _Entity(
        get_observations,
        ObservationFilter,
        export_observations.COLUMNS,
        export_observations.export_observations_excel,
        export_observations.export_observations_csv,
    ),
    Report_Entity.ENTITY_LICENSE_COMPONENTS: _Entity(
        get_license_components,
        LicenseComponentFilter,
        export_license_components.COLUMNS,
        export_license_components.export_license_components_excel_queryset,
        export_license_components.export_license_components_csv_queryset,
    ),
}


def get_columns(entity: str) -> list[ExportColumn]:
    return _get_entity(entity).columns


def validate_report(entity: str, query: str, columns: list[str]) -> None:
    select_columns(get_columns(entity), columns)
    filter_queryset(entity, query)


def filter_queryset(entity: str, query: str) -> QuerySet:
    report_entity = _get_entity(entity)
    params = QueryDict(query)
    filterset = report_entity.filterset(params, queryset=report_entity.queryset())

    # Unknown parameters would be ignored by the filterset and the report would silently show too much
    unknown = sorted(set(params.keys()) - set(filterset.filters.keys()))
    if unknown:
        raise ValidationError({"query": f"Unknown filters: {', '.join(unknown)}"})
    if not filterset.is_valid():
        raise ValidationError({"query": filterset.errors})

    return filterset.qs


def run_report(report: Report) -> FileResponse:
    report_entity = _get_entity(report.entity)
    queryset = filter_queryset(report.entity, report.query)
    try:
        name = get_valid_filename(report.name)
    except SuspiciousFileOperation:
        # Raised when the name has no character that is allowed in a filename, e.g. "???"
        name = "report"

    if report.format == Report_Format.FORMAT_CSV:
        response = report_entity.export_csv(queryset, report.columns)
        response["Content-Disposition"] = content_disposition_header(True, f"{name}.csv")
        return response

    return excel_response(report_entity.export_excel(queryset, report.columns), f"{name}.xlsx")


def _get_entity(entity: str) -> _Entity:
    report_entity = _ENTITIES.get(entity)
    if not report_entity:
        raise ValidationError({"entity": f"Unknown entity: {entity}"})
    return report_entity
