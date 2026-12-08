from django.contrib.auth.models import AnonymousUser
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from application.authorization.api.permissions_base import check_object_permission
from application.authorization.services.authorization import (
    user_has_instance_permission,
)
from application.authorization.services.roles_permissions import Permissions
from application.vex.models import CSAF, OpenVEX


class UserHasVEXPermission(BasePermission):
    def has_object_permission(self, request: Request, view: APIView, obj: CSAF | OpenVEX) -> bool:
        return check_object_permission(
            request=request,
            object_to_check=obj,
            get_permission=Permissions.VEX_View,
            put_permission=Permissions.VEX_Edit,
            delete_permission=Permissions.VEX_Delete,
        )


VEX_COUNTER_METHOD_PERMISSIONS = {
    "POST": Permissions.VEX_Counter_Create,
    "PUT": Permissions.VEX_Counter_Edit,
    "PATCH": Permissions.VEX_Counter_Edit,
    "DELETE": Permissions.VEX_Counter_Delete,
}

VEX_DOCUMENT_METHOD_PERMISSIONS = {
    "GET": Permissions.VEX_Document_View,
    "HEAD": Permissions.VEX_Document_View,
    "OPTIONS": Permissions.VEX_Document_View,
    "POST": Permissions.VEX_Document_Import,
    "DELETE": Permissions.VEX_Document_Delete,
}


class UserHasVEXCounterPermission(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        if request.method in SAFE_METHODS:
            return True

        return _has_method_permission(request, VEX_COUNTER_METHOD_PERMISSIONS)


class UserHasVEXDocumentPermission(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        return _has_method_permission(request, VEX_DOCUMENT_METHOD_PERMISSIONS)


def _has_method_permission(request: Request, method_permissions: dict[str, Permissions]) -> bool:
    if not request.user or isinstance(request.user, AnonymousUser):
        return False

    permission = method_permissions.get(request.method or "")
    return bool(permission and user_has_instance_permission(permission, request.user))
