from typing import Any

from rest_framework.serializers import (
    CharField,
    ModelSerializer,
    Serializer,
    SerializerMethodField,
    ValidationError,
)

from application.access_control.api.serializers import (
    AuthorizationGroupNameSerializer,
    UserNameSerializer,
)
from application.access_control.services.current_user import get_current_user
from application.commons.services.export import select_columns
from application.reports.models import Report
from application.reports.queries.report import get_own_reports
from application.reports.services.report import (
    check_shared_with,
    filter_queryset,
    get_columns,
)


class ReportSerializer(ModelSerializer):
    shared_by = SerializerMethodField()
    # Names from the report, the owner may not be able to look up a share anymore, e.g. after leaving the group
    shared_with_data = UserNameSerializer(source="shared_with", many=True, read_only=True)
    shared_with_authorization_groups_data = AuthorizationGroupNameSerializer(
        source="shared_with_authorization_groups", many=True, read_only=True
    )

    class Meta:
        model = Report
        exclude = ["user"]

    def get_shared_by(self, obj: Report) -> str | None:
        # Only set for reports of other users
        if obj.user == get_current_user():
            return None
        return obj.user.full_name or obj.user.username

    def to_representation(self, instance: Report) -> dict[str, Any]:
        data = super().to_representation(instance)
        # Recipients must not see with whom else the report is shared
        if instance.user != get_current_user():
            data["shared_with"] = []
            data["shared_with_authorization_groups"] = []
            data["shared_with_data"] = []
            data["shared_with_authorization_groups_data"] = []
        return data

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        # Entity and filters are fixed when the report is saved from a list
        if self.instance:
            attrs.pop("entity", None)
            attrs.pop("query", None)

        def current(field: str, default: Any) -> Any:
            return attrs.get(field, getattr(self.instance, field, default))

        name = current("name", "")
        same_name = get_own_reports().filter(name=name)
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

        if "shared_with" in attrs:
            # Sharing a report with oneself makes no sense
            attrs["shared_with"] = [user for user in attrs["shared_with"] if user != get_current_user()]
        for field in ("shared_with", "shared_with_authorization_groups"):
            if field in attrs:
                # Only new shares are checked, a share that lost its permission must not block editing the report
                old = set(getattr(self.instance, field).all()) if self.instance else set()
                check_shared_with(field, current("query", ""), [obj for obj in attrs[field] if obj not in old])
        return attrs


class ReportColumnSerializer(Serializer):
    field = CharField()
    header = CharField()
