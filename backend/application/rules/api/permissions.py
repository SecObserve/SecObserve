from django.contrib.auth.models import AnonymousUser
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from application.authorization.api.permissions_base import (
    check_object_permission,
    check_post_permission,
)
from application.authorization.services.authorization import (
    user_has_instance_permission,
)
from application.authorization.services.roles_permissions import Permissions
from application.core.models import Product
from application.rules.models import Rule

GENERAL_RULE_ACTION_PERMISSIONS = {
    "create": Permissions.General_Rule_Create,
    "update": Permissions.General_Rule_Edit,
    "partial_update": Permissions.General_Rule_Edit,
    "destroy": Permissions.General_Rule_Delete,
    "approval": Permissions.General_Rule_Approval,
    "simulate": Permissions.General_Rule_Edit,
    "evaluate": Permissions.General_Rule_Edit,
}


class UserHasGeneralRulePermission(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        if request.method in SAFE_METHODS:
            return True

        if not request.user:
            return False

        if isinstance(request.user, AnonymousUser):
            return False

        permission = GENERAL_RULE_ACTION_PERMISSIONS.get(getattr(view, "action", None) or "")
        return bool(permission and user_has_instance_permission(permission, request.user))


class UserHasProductRulePermission(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        if "/simulate" in request.path:
            # Permission will be checked in the view
            return True

        return check_post_permission(request, Product, "product", Permissions.Product_Rule_Create)

    def has_object_permission(self, request: Request, view: APIView, obj: Rule) -> bool:
        return check_object_permission(
            request=request,
            object_to_check=obj,
            get_permission=Permissions.Product_Rule_View,
            put_permission=Permissions.Product_Rule_Edit,
            delete_permission=Permissions.Product_Rule_Delete,
        )
