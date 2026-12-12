from typing import Any, Optional

from django.db.models import Q
from rest_framework.exceptions import PermissionDenied

from application.access_control.models import Instance_Permission, User
from application.access_control.services.current_user import get_current_user
from application.authorization.services.roles_permissions import (
    Instance_Areas,
    Instance_Roles,
    Permissions,
    Roles,
    get_instance_roles_with_permissions,
    get_roles_with_permissions,
)
from application.core.models import (
    Branch,
    Observation,
    Observation_Log,
    Product,
    Product_Authorization_Group_Member,
    Product_Invitation,
    Product_Member,
    Service,
)
from application.core.queries.product_member import (
    get_highest_role_of_product_authorization_group_members_for_user,
    get_product_member,
)
from application.core.services.assessment_approver import (
    assessment_approvers_configured,
    is_user_designated_assessment_approver,
)
from application.import_observations.models import (
    Api_Configuration,
    Vulnerability_Check,
)
from application.licenses.models import Concluded_License, License_Component
from application.notifications.models import Webhook
from application.rules.models import Rule
from application.scancodeio.models import ScanCodeIO_Project
from application.vex.models import VEX_Base


def user_has_permission(  # pylint: disable=too-many-return-statements,too-many-branches
    obj: Any, permission: Permissions, user: User = None
) -> bool:
    # There are a lot of different objects that need to be checked for permissions.
    # Refactoring it wouldn't make it more readable.

    if user is None:
        user = get_current_user()

    if user is None:
        return False

    if user.is_superuser:
        return True

    if (
        isinstance(obj, Product)
        and not obj.is_product_group
        and permission not in Permissions.get_product_group_permissions()
    ):
        role = get_highest_user_role(obj, user)
        has_role_permission = bool(role and role_has_permission(role, permission))
        # With designated approvers configured, only they (with an approval-capable role) may approve assessments.
        if permission == Permissions.Observation_Log_Approval and assessment_approvers_configured(obj):
            return has_role_permission and (role == Roles.Owner or is_user_designated_assessment_approver(obj, user))
        return has_role_permission

    if isinstance(obj, Product) and obj.is_product_group:
        role = get_highest_user_role(obj, user)
        return bool(role and role_has_permission(role, permission))

    if isinstance(obj, Product_Member) and permission in Permissions.get_product_member_permissions():
        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, Product_Invitation) and permission in Permissions.get_product_member_permissions():
        return user_has_permission(obj.product, permission, user)

    if (
        isinstance(obj, Product_Authorization_Group_Member)
        and permission in Permissions.get_product_authorization_group_member_permissions()
    ):
        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, Rule) and permission in Permissions.get_product_rule_permissions():
        if not obj.product:
            raise NoAuthorizationImplementedError("No authorization implemented for General Rules")

        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, Branch) and permission in Permissions.get_branch_permissions():
        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, Service) and permission in Permissions.get_service_permissions():
        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, Observation) and permission in Permissions.get_observation_permissions():
        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, Observation_Log) and permission in Permissions.get_observation_log_permissions():
        return user_has_permission(obj.observation.product, permission, user)

    if isinstance(obj, Api_Configuration) and permission in Permissions.get_api_configuration_permissions():
        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, Webhook) and permission in Permissions.get_webhook_permissions():
        # Global webhooks are for superusers only, they have been handled above
        if obj.product is None:
            return False
        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, VEX_Base) and permission in Permissions.get_vex_permissions():
        if user == obj.user:
            return True
        if obj.product:
            return user_has_permission(obj.product, permission, user)
        return False

    if isinstance(obj, Vulnerability_Check) and permission in Permissions.get_vulnerability_check_permissions():
        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, ScanCodeIO_Project) and permission in Permissions.get_scancodeio_project_permissions():
        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, License_Component) and permission in Permissions.get_component_license_permissions():
        return user_has_permission(obj.product, permission, user)

    if isinstance(obj, Concluded_License) and permission in Permissions.get_concluded_license_permissions():
        return user_has_permission(obj.product, permission, user)

    raise NoAuthorizationImplementedError(
        f"No authorization implemented for class {type(obj).__name__} and permission {permission}"
    )


def get_instance_permissions(user: User = None) -> set[Permissions]:
    if user is None:
        user = get_current_user()

    if user is None:
        return set()

    instance_roles_with_permissions = get_instance_roles_with_permissions()
    if user.is_superuser:
        return set().union(*(p for roles in instance_roles_with_permissions.values() for p in roles.values()))

    # A user can become external at OIDC login, product API token users must never have instance permissions
    if user.is_external or user.username.startswith("-product-"):
        return set()

    permissions: set[Permissions] = set()
    for area, role in Instance_Permission.objects.filter(Q(user=user) | Q(authorization_group__users=user)).values_list(
        "area", "role"
    ):
        if area in Instance_Areas and role in Instance_Roles:
            permissions |= instance_roles_with_permissions[Instance_Areas(area)].get(Instance_Roles(role), set())
    return permissions


def user_has_instance_permission(permission: Permissions, user: User = None) -> bool:
    return permission in get_instance_permissions(user)


def user_has_permission_or_403(obj: Any, permission: Permissions, user: User = None) -> None:
    if not user_has_permission(obj, permission, user):
        raise PermissionDenied()


def role_has_permission(role: Roles, permission: Permissions) -> bool:
    if not Permissions.has_value(permission):
        raise PermissionDoesNotExistError(f"Permission {permission} does not exist")

    if not Roles.has_value(role):
        raise RoleDoesNotExistError(f"Role {role} does not exist")

    roles = get_roles_with_permissions()
    permissions = roles.get(role)
    if not permissions:
        return False
    return permission in permissions


def get_highest_user_role(product: Product, user: User = None) -> Optional[Roles]:
    if user is None:
        user = get_current_user()

    if not user:
        return None

    if user.is_superuser:
        return Roles.Owner

    user_member = get_product_member(product, user)
    user_product_role = user_member.role if user_member else 0

    user_product_group_role = 0
    if product.product_group:
        user_product_group_member = get_product_member(product.product_group, user)
        user_product_group_role = user_product_group_member.role if user_product_group_member else 0

    authorization_group_role = get_highest_role_of_product_authorization_group_members_for_user(product, user)
    highest_role = max(user_product_role, user_product_group_role, authorization_group_role, user.instance_role or 0)

    if highest_role:
        return Roles(highest_role)

    return None


class NoAuthorizationImplementedError(Exception):
    def __init__(self, message: str):
        self.message = message


class PermissionDoesNotExistError(Exception):
    def __init__(self, message: str):
        self.message = message


class RoleDoesNotExistError(Exception):
    def __init__(self, message: str):
        self.message = message
