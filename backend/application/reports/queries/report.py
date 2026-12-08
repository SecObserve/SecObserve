from django.db.models import Q
from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.reports.models import Report


def get_reports() -> QuerySet[Report]:
    user = get_current_user()

    if user is None:
        return Report.objects.none()

    # Own reports and reports shared with the user, directly or via an authorization group
    return (
        Report.objects.filter(Q(user=user) | Q(shared_with=user) | Q(shared_with_authorization_groups__users=user))
        .distinct()
        .order_by("name", "id")
    )


def get_own_reports() -> QuerySet[Report]:
    user = get_current_user()

    if user is None:
        return Report.objects.none()

    return Report.objects.filter(user=user).order_by("name", "id")
