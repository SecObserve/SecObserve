from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.audit_trail.models import Instance_Audit_Event


def get_instance_audit_events() -> QuerySet[Instance_Audit_Event]:
    user = get_current_user()

    if user is None or not user.is_superuser:
        return Instance_Audit_Event.objects.none()

    return Instance_Audit_Event.objects.all().order_by("-created", "-id")
