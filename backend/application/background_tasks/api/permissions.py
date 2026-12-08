from django.contrib.auth.models import AnonymousUser
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from application.authorization.services.authorization import (
    user_has_instance_permission,
)
from application.authorization.services.roles_permissions import Permissions


class UserHasBackgroundTaskPermission(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        if not request.user or isinstance(request.user, AnonymousUser):
            return False

        permission = (
            Permissions.Background_Task_Run
            if getattr(view, "action", None) == "run"
            else Permissions.Background_Task_View
        )
        return user_has_instance_permission(permission, request.user)
