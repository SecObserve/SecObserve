from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.reports.models import Report


def get_reports() -> QuerySet[Report]:
    user = get_current_user()

    if user is None:
        return Report.objects.none()

    # Reports are private to their owner
    return Report.objects.filter(user=user).order_by("name", "id")
