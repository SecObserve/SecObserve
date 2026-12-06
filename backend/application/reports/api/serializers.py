from typing import Any

from rest_framework.serializers import (
    CharField,
    ModelSerializer,
    Serializer,
    ValidationError,
)

from application.reports.models import Report
from application.reports.services.report import validate_report


class ReportSerializer(ModelSerializer):
    class Meta:
        model = Report
        exclude = ["user"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        def current(field: str, default: Any) -> Any:
            return attrs.get(field, getattr(self.instance, field, default))

        columns = current("columns", [])
        if not isinstance(columns, list) or not all(isinstance(column, str) for column in columns):
            raise ValidationError({"columns": "Columns must be a list of strings"})

        validate_report(current("entity", ""), current("query", ""), columns)
        return attrs


class ReportColumnSerializer(Serializer):
    field = CharField()
    header = CharField()
