from django_filters import CharFilter, ChoiceFilter, FilterSet, OrderingFilter

from application.reports.models import Report
from application.reports.types import Report_Format


class ReportFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")
    # "format" is reserved by DRF for the URL format override
    report_format = ChoiceFilter(field_name="format", choices=Report_Format.FORMAT_CHOICES)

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
        fields = ["name", "entity", "report_format"]
