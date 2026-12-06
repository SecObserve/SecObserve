from typing import Any

from rest_framework.serializers import (
    CharField,
    ModelSerializer,
    Serializer,
    ValidationError,
)

from application.commons.services.export import select_columns
from application.reports.models import Report
from application.reports.queries.report import get_reports
from application.reports.services.report import filter_queryset, get_columns


class ReportSerializer(ModelSerializer):
    class Meta:
        model = Report
        exclude = ["user"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        # Entity and filters are fixed when the report is saved from a list
        if self.instance:
            attrs.pop("entity", None)
            attrs.pop("query", None)

        def current(field: str, default: Any) -> Any:
            return attrs.get(field, getattr(self.instance, field, default))

        name = current("name", "")
        same_name = get_reports().filter(name=name)
        if self.instance:
            same_name = same_name.exclude(pk=self.instance.pk)
        if same_name.exists():
            raise ValidationError({"name": f"Report with name {name} already exists"})

        columns = current("columns", [])
        if not isinstance(columns, list) or not all(isinstance(column, str) for column in columns):
            raise ValidationError({"columns": "Columns must be a list of strings"})

        entity = current("entity", "")
        select_columns(get_columns(entity), columns)
        # The query cannot change after creation, a filter that became invalid must not block editing the report
        if not self.instance:
            filter_queryset(entity, attrs.get("query", ""))
        return attrs


class ReportColumnSerializer(Serializer):
    field = CharField()
    header = CharField()
