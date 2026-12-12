from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from django.db.models import QuerySet
from django.db.models.signals import m2m_changed, post_delete, post_save

from application.access_control.models import User
from application.audit_trail.services.audit_trail import (
    create_audit_event,
    get_changes,
    get_created_values,
)
from application.audit_trail.types import Audit_Action, Audit_Object_Type
from application.authorization.services.roles_permissions import Instance_Areas
from application.core.models import Product, Product_Member

PRODUCT_API_TOKEN_USER_PREFIX = "-product-"


@dataclass(frozen=True)
class Tracked_Model:
    object_type: str
    # Without a product, the event is recorded in the instance audit trail
    get_product: Callable[[Any], Optional[Product]] = lambda instance: instance.product
    get_name: Callable[[Any], str] = str
    ignored_fields: set[str] = field(default_factory=set)
    masked_fields: set[str] = field(default_factory=set)
    # Object type for instance events of models that can belong to a product or not
    instance_object_type: Optional[str] = None
    is_ignored: Callable[[Any], bool] = lambda instance: False


def _no_product(instance: Any) -> Optional[Product]:  # pylint: disable=unused-argument
    return None


def _is_product_api_token_user(user: Any) -> bool:
    return user.username.startswith(PRODUCT_API_TOKEN_USER_PREFIX)


def _get_api_token_product(api_token: Any) -> Optional[Product]:
    if not _is_product_api_token_user(api_token.user):
        return None
    product_member = Product_Member.objects.filter(user=api_token.user).select_related("product").first()
    return product_member.product if product_member else None


def _get_license_policy_item_name(item: Any) -> str:
    license_name = item.license_group or item.license or item.license_expression or item.non_spdx_license
    return f"{item.license_policy} / {license_name}"


# Lazy model references, so that the app doesn't need to import apps from higher layers
TRACKED_MODELS = {
    "core.Product": Tracked_Model(
        object_type=Audit_Object_Type.PRODUCT,
        get_product=lambda instance: instance,
        ignored_fields={
            "last_observation_change",
            "last_license_change",
            "security_gate_passed",
            "has_cloud_resource",
            "has_component",
            "has_docker_image",
            "has_endpoint",
            "has_kubernetes_resource",
            "has_source",
            "has_potential_duplicates",
        },
        masked_fields={"issue_tracker_api_key", "notification_ms_teams_webhook", "notification_slack_webhook"},
    ),
    "core.Branch": Tracked_Model(
        object_type=Audit_Object_Type.BRANCH,
        # The default branch is shown as a change of the product
        ignored_fields={"last_import", "is_default_branch"},
    ),
    "core.Service": Tracked_Model(object_type=Audit_Object_Type.SERVICE),
    "core.Product_Member": Tracked_Model(
        object_type=Audit_Object_Type.PRODUCT_MEMBER,
        get_name=lambda instance: str(instance.user),
    ),
    "core.Product_Authorization_Group_Member": Tracked_Model(
        object_type=Audit_Object_Type.PRODUCT_AUTHORIZATION_GROUP_MEMBER,
        get_name=lambda instance: str(instance.authorization_group),
    ),
    "rules.Rule": Tracked_Model(
        object_type=Audit_Object_Type.PRODUCT_RULE,
        instance_object_type=Audit_Object_Type.GENERAL_RULE,
        # Approvals are recorded with their own events
        ignored_fields={"user", "approval_status", "rejection_remark", "approval_date", "approval_user"},
    ),
    "import_observations.Api_Configuration": Tracked_Model(
        object_type=Audit_Object_Type.API_CONFIGURATION,
        get_name=lambda instance: instance.name,
        masked_fields={"api_key", "basic_auth_password"},
    ),
    "scancodeio.ScanCodeIO_Project": Tracked_Model(
        object_type=Audit_Object_Type.SCANCODEIO_PROJECT, masked_fields={"webhook_token_hash"}
    ),
    "notifications.Webhook": Tracked_Model(
        object_type=Audit_Object_Type.WEBHOOK,
        instance_object_type=Audit_Object_Type.GLOBAL_WEBHOOK,
        get_name=lambda instance: instance.name,
        ignored_fields={"consecutive_failures", "next_attempt_at", "user"},
        masked_fields={"secret", "url"},
    ),
    "access_control.API_Token_Multiple": Tracked_Model(
        object_type=Audit_Object_Type.API_TOKEN,
        get_product=_get_api_token_product,
        get_name=lambda instance: (
            instance.name if _is_product_api_token_user(instance.user) else f"{instance.user} / {instance.name}"
        ),
        # The user is part of the name
        ignored_fields={"user"},
        masked_fields={"api_token_hash", "api_token_digest"},
    ),
    # Instance level
    "access_control.User": Tracked_Model(
        object_type=Audit_Object_Type.USER,
        get_product=_no_product,
        # Personal preferences and technical fields
        ignored_fields={
            "last_login",
            "date_joined",
            "oidc_groups_hash",
            "setting_theme",
            "setting_list_size",
            "setting_package_info_preference",
            "setting_metrics_timespan",
            "setting_rows_per_page",
            "setting_hidden_observation_columns",
            "notification_ms_teams_webhook",
            "notification_slack_webhook",
            "notification_email_active",
            "notification_ms_teams_active",
            "notification_slack_active",
        },
        masked_fields={"password"},
        # Product API token users are recorded with the API token in the product audit trail
        is_ignored=_is_product_api_token_user,
    ),
    "access_control.Authorization_Group": Tracked_Model(
        object_type=Audit_Object_Type.AUTHORIZATION_GROUP, get_product=_no_product
    ),
    "access_control.Authorization_Group_Member": Tracked_Model(
        object_type=Audit_Object_Type.AUTHORIZATION_GROUP_MEMBER, get_product=_no_product
    ),
    "access_control.Instance_Permission": Tracked_Model(
        object_type=Audit_Object_Type.INSTANCE_PERMISSION,
        get_product=_no_product,
        get_name=lambda instance: (
            f"{instance.user or instance.authorization_group} / {Instance_Areas(instance.area).name.replace('_', ' ')}"
        ),
    ),
    "access_control.JWT_Secret": Tracked_Model(
        object_type=Audit_Object_Type.JWT_SECRET,
        get_product=_no_product,
        get_name=lambda instance: "JWT secret",
        masked_fields={"secret"},
    ),
    "licenses.License_Group": Tracked_Model(object_type=Audit_Object_Type.LICENSE_GROUP, get_product=_no_product),
    "licenses.License_Group_Member": Tracked_Model(
        object_type=Audit_Object_Type.LICENSE_GROUP_MEMBER, get_product=_no_product
    ),
    "licenses.License_Group_Authorization_Group_Member": Tracked_Model(
        object_type=Audit_Object_Type.LICENSE_GROUP_AUTHORIZATION_GROUP_MEMBER, get_product=_no_product
    ),
    "licenses.License_Policy": Tracked_Model(object_type=Audit_Object_Type.LICENSE_POLICY, get_product=_no_product),
    "licenses.License_Policy_Item": Tracked_Model(
        object_type=Audit_Object_Type.LICENSE_POLICY_ITEM,
        get_product=_no_product,
        get_name=_get_license_policy_item_name,
        ignored_fields={"numerical_evaluation_result"},
    ),
    "licenses.License_Policy_Member": Tracked_Model(
        object_type=Audit_Object_Type.LICENSE_POLICY_MEMBER, get_product=_no_product
    ),
    "licenses.License_Policy_Authorization_Group_Member": Tracked_Model(
        object_type=Audit_Object_Type.LICENSE_POLICY_AUTHORIZATION_GROUP_MEMBER, get_product=_no_product
    ),
    "vex.VEX_Document": Tracked_Model(
        object_type=Audit_Object_Type.VEX_DOCUMENT,
        get_product=_no_product,
        get_name=lambda instance: f"{instance.type} {instance.document_id} / {instance.version}",
    ),
    "vex.VEX_Counter": Tracked_Model(
        object_type=Audit_Object_Type.VEX_COUNTER,
        get_product=_no_product,
        get_name=lambda instance: f"{instance.document_id_prefix} / {instance.year}",
        # Incremented with every exported VEX document
        ignored_fields={"counter"},
    ),
    "commons.Settings": Tracked_Model(
        object_type=Audit_Object_Type.SETTINGS,
        get_product=_no_product,
        get_name=lambda instance: "Settings",
        masked_fields={
            "exception_ms_teams_webhook",
            "exception_slack_webhook",
            "observation_title_notification_ms_teams_webhook",
            "observation_title_notification_slack_webhook",
            "vulnerablecode_api_key",
            "scancodeio_api_key",
        },
    ),
}

# Many-to-many relations that are not changed via their through models: through model -> (owner model, field)
M2M_FIELDS = {
    "core.Product_assessment_approvers": ("core.Product", "assessment_approvers"),
    "core.Product_assessment_approver_authorization_groups": (
        "core.Product",
        "assessment_approver_authorization_groups",
    ),
    "licenses.License_Group_licenses": ("licenses.License_Group", "licenses"),
    # Used by the OIDC group synchronization
    "access_control.Authorization_Group_Member": ("access_control.Authorization_Group", "users"),
}


def connect_signals() -> None:
    for model in TRACKED_MODELS:
        post_save.connect(audit_post_save, sender=model)
        post_delete.connect(audit_post_delete, sender=model)
    for through_model in M2M_FIELDS:
        m2m_changed.connect(audit_m2m_changed, sender=through_model)


def audit_post_save(  # pylint: disable=too-many-arguments
    sender: Any,
    instance: Any,
    created: bool,
    raw: bool = False,
    update_fields: Optional[frozenset[str]] = None,
    **kwargs: Any,
) -> None:
    tracked_model = _get_tracked_model(sender)
    # Fixtures are loaded raw
    if raw or tracked_model.is_ignored(instance):
        return
    # Django saves only the password when it rehashes it at login, this is not a change of the password
    if isinstance(instance, User) and update_fields == frozenset({"password"}):
        return

    product = tracked_model.get_product(instance)

    if created:
        values = get_created_values(instance, tracked_model.ignored_fields, tracked_model.masked_fields)
        _create_audit_event(tracked_model, product, instance, Audit_Action.CREATED, values or None)
        if isinstance(instance, Product):
            _create_product_group_event(instance.product_group_id, instance, "added")
        return

    # Some models are only created and deleted
    if not hasattr(instance, "get_dirty_fields"):
        return

    changes = get_changes(instance, tracked_model.ignored_fields, tracked_model.masked_fields, update_fields)
    if changes:
        _create_audit_event(tracked_model, product, instance, Audit_Action.CHANGED, changes)
        if isinstance(instance, Product) and "product_group" in changes:
            old_product_group_id = instance.get_dirty_fields(check_relationship=True)["product_group"]
            _create_product_group_event(old_product_group_id, instance, "removed")
            _create_product_group_event(instance.product_group_id, instance, "added")


def audit_post_delete(sender: Any, instance: Any, origin: Any = None, **kwargs: Any) -> None:
    # The deletion of a product cascades to its objects, only the deletion of the product itself is recorded
    if not isinstance(instance, Product) and _is_product_deletion(origin):
        return

    tracked_model = _get_tracked_model(sender)
    if tracked_model.is_ignored(instance):
        return

    product = tracked_model.get_product(instance)
    # Instance events only for the deleted object itself, not for cascaded deletions like the members of a group
    # or the old row of a singleton
    if product or origin is instance:
        _create_audit_event(tracked_model, product, instance, Audit_Action.DELETED)

    # Not when the product group itself is being deleted
    if isinstance(instance, Product) and not (isinstance(origin, Product) and origin.pk == instance.product_group_id):
        _create_product_group_event(instance.product_group_id, instance, "removed")


def audit_m2m_changed(  # pylint: disable=too-many-arguments
    sender: Any, instance: Any, *, action: str, reverse: bool, model: Any, pk_set: Optional[set[int]], **kwargs: Any
) -> None:
    if action not in ("post_add", "post_remove") or not pk_set:
        return

    owner_model, field_name = M2M_FIELDS[sender._meta.label]
    tracked_model = TRACKED_MODELS[owner_model]
    change_type = "added" if action == "post_add" else "removed"
    related_objects = model.objects.filter(pk__in=pk_set)

    # Reverse: the instance has been added to or removed from the owners, e.g. user.authorization_groups.add(group)
    if reverse:
        for owner in related_objects:
            _create_audit_event(
                tracked_model,
                tracked_model.get_product(owner),
                owner,
                Audit_Action.CHANGED,
                {field_name: {change_type: [str(instance)]}},
            )
        return

    names = sorted(str(related_object) for related_object in related_objects)
    _create_audit_event(
        tracked_model,
        tracked_model.get_product(instance),
        instance,
        Audit_Action.CHANGED,
        {field_name: {change_type: names}},
    )


def _create_product_group_event(product_group_id: Optional[int], product: Product, change_type: str) -> None:
    product_group = Product.objects.filter(pk=product_group_id).first() if product_group_id else None
    if product_group:
        _create_audit_event(
            TRACKED_MODELS["core.Product"],
            product_group,
            product_group,
            Audit_Action.CHANGED,
            {"products": {change_type: [product.name]}},
        )


def _get_tracked_model(sender: Any) -> Tracked_Model:
    return TRACKED_MODELS[sender._meta.label]


def _is_product_deletion(origin: Any) -> bool:
    return isinstance(origin, Product) or (isinstance(origin, QuerySet) and origin.model is Product)


def _create_audit_event(
    tracked_model: Tracked_Model,
    product: Optional[Product],
    instance: Any,
    action: str,
    changes: Optional[dict] = None,
) -> None:
    create_audit_event(
        product=product,
        object_type=(
            tracked_model.instance_object_type
            if not product and tracked_model.instance_object_type
            else tracked_model.object_type
        ),
        object_id=instance.pk,
        object_name=tracked_model.get_name(instance),
        action=action,
        changes=changes,
    )
