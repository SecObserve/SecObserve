from typing import Any

from django.db.models import QuerySet
from django_filters import (
    BooleanFilter,
    CharFilter,
    ChoiceFilter,
    FilterSet,
    NumberFilter,
    OrderingFilter,
)

from application.access_control.services.current_user import get_current_user
from application.reports.models import Report
from application.reports.types import Report_Format


class ReportFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")
    # "format" is reserved by DRF for the URL format override
    report_format = ChoiceFilter(field_name="format", choices=Report_Format.FORMAT_CHOICES)
    # Yes: shared with the current user by others, no: own reports
    shared = BooleanFilter(field_name="shared", method="get_shared")
    shared_by = NumberFilter(field_name="user")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("name", "name"),
            ("entity", "entity"),
            ("format", "format"),
        ),
    )

    class Meta:
        model = Report
        fields = ["name", "entity", "report_format", "shared", "shared_by"]

    def get_shared(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        if value is None:
            return queryset
        if value:
            return queryset.exclude(user=get_current_user())
        return queryset.filter(user=get_current_user())
