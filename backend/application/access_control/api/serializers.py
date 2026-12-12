from datetime import date
from typing import Any, Optional

from django.contrib.auth.hashers import make_password
from rest_framework.serializers import (
    BooleanField,
    CharField,
    DateField,
    IntegerField,
    ModelSerializer,
    Serializer,
    SerializerMethodField,
    ValidationError,
)

from application.access_control.models import (
    API_Token_Multiple,
    Authorization_Group,
    Authorization_Group_Member,
    Instance_Permission,
    User,
)
from application.access_control.queries.api_token import get_api_tokens_for_user
from application.access_control.queries.authorization_group_member import (
    get_authorization_group_member,
)
from application.access_control.services.current_user import get_current_user
from application.access_control.services.user_api_token import (
    get_product_id_from_api_token_user_name,
)
from application.access_control.types import ObservationColumn
from application.authorization.services.authorization import get_instance_permissions
from application.authorization.services.roles_permissions import (
    Instance_Areas,
    Instance_Roles,
    Permissions,
    Roles,
    get_instance_roles_with_permissions,
)
from application.commons.services.functions import get_comma_separated_as_list
from application.core.models import (
    Product,
    Product_Authorization_Group_Member,
    Product_Member,
)
from application.core.services.product_invitation import product_invitation_accept
from application.notifications.models import Product_Notification


class NestedAuthorizationGroupSerializer(ModelSerializer):
    class Meta:
        model = Authorization_Group
        exclude = ["users"]


class UserNameSerializer(ModelSerializer):
    full_name = SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "full_name"]

    def get_full_name(self, obj: User) -> str:
        if not obj.is_active:
            return f"{obj.full_name} (inactive)"

        return obj.full_name


class UserListSerializer(UserNameSerializer):
    permissions = SerializerMethodField()
    has_password = SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "full_name",
            "email",
            "is_active",
            "is_superuser",
            "is_external",
            "is_service_account",
            "instance_role",
            "setting_theme",
            "setting_list_size",
            "setting_package_info_preference",
            "setting_metrics_timespan",
            "setting_rows_per_page",
            "setting_hidden_observation_columns",
            "permissions",
            "oidc_groups_hash",
            "is_oidc_user",
            "date_joined",
            "has_password",
        ]

    def to_representation(self, instance: User) -> dict[str, Any]:
        data = super().to_representation(instance)

        user = get_current_user()
        if user and not user.is_superuser and user.pk != instance.pk:
            data.pop("email")
            data.pop("first_name")
            data.pop("last_name")
            data.pop("is_active")
            data.pop("is_superuser")
            data.pop("is_external")
            data.pop("is_service_account")
            data.pop("instance_role")
            data.pop("setting_theme")
            data.pop("setting_list_size")
            data.pop("setting_package_info_preference")
            data.pop("setting_metrics_timespan")
            data.pop("setting_rows_per_page")
            data.pop("setting_hidden_observation_columns")
            data.pop("permissions")
            data.pop("oidc_groups_hash")
            data.pop("is_oidc_user")
            data.pop("date_joined")
            data.pop("has_password")

        return data

    def get_permissions(self, obj: User) -> list[Permissions]:
        return _get_user_permissions(obj)

    def get_has_password(self, obj: User) -> bool:
        return bool(obj.password and obj.password != "" and obj.has_usable_password())  # nosec B105
        # eliminate false positive, password is not hardcoded


class UserListSuperuserSerializer(UserListSerializer):
    # Annotated by get_users_without_api_tokens for superusers
    has_instance_permissions = BooleanField(read_only=True)

    class Meta(UserListSerializer.Meta):
        fields = UserListSerializer.Meta.fields + ["has_instance_permissions"]


def _get_user_permissions(user: User = None) -> list[Permissions]:
    if not user:
        user = get_current_user()

    permissions = []

    if user and not user.is_external:
        permissions.append(Permissions.Product_Create)
        permissions.append(Permissions.Product_Group_Create)

    return permissions


class UserSerializer(UserListSerializer):
    full_name = SerializerMethodField()
    has_authorization_groups = SerializerMethodField()
    has_product_group_members = SerializerMethodField()
    has_product_members = SerializerMethodField()
    has_api_tokens = SerializerMethodField()
    has_instance_permissions = SerializerMethodField()
    has_product_notifications = SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "full_name",
            "email",
            "is_active",
            "is_superuser",
            "is_external",
            "is_service_account",
            "instance_role",
            "setting_theme",
            "setting_list_size",
            "setting_package_info_preference",
            "setting_metrics_timespan",
            "setting_rows_per_page",
            "setting_hidden_observation_columns",
            "permissions",
            "oidc_groups_hash",
            "is_oidc_user",
            "date_joined",
            "has_password",
            "has_authorization_groups",
            "has_product_group_members",
            "has_product_members",
            "has_api_tokens",
            "has_instance_permissions",
            "has_product_notifications",
            "notification_email_active",
            "notification_ms_teams_active",
            "notification_slack_active",
            "notification_ms_teams_webhook",
            "notification_slack_webhook",
        ]

    def to_representation(self, instance: User) -> dict[str, Any]:
        data = super().to_representation(instance)

        user = get_current_user()
        if user and not user.is_superuser and user.pk != instance.pk:
            data.pop("has_authorization_groups")
            data.pop("has_product_group_members")
            data.pop("has_product_members")
            data.pop("has_api_tokens")
            data.pop("has_instance_permissions")
            data.pop("has_product_notifications")
            data.pop("notification_email_active")
            data.pop("notification_ms_teams_active")
            data.pop("notification_slack_active")

        # Webhooks are personal credentials, they are not disclosed to other users,
        # not even to superusers
        if user and user.pk != instance.pk:
            data.pop("notification_ms_teams_webhook", None)
            data.pop("notification_slack_webhook", None)

        return data

    # Instance permissions need a query, so only the single user gets them, not every row of a list
    def get_permissions(self, obj: User) -> list[Permissions]:
        user = get_current_user()
        # Like has_instance_permissions, other users' instance permissions are only shown to superusers
        if user and not user.is_superuser and user.pk != obj.pk:
            return _get_user_permissions(obj)
        return _get_user_permissions(obj) + sorted(get_instance_permissions(obj))

    def get_full_name(self, obj: User) -> str:
        return obj.full_name

    def get_has_authorization_groups(self, obj: User) -> bool:
        return Authorization_Group_Member.objects.filter(user=obj).exists()

    def get_has_product_group_members(self, obj: User) -> bool:
        return Product_Member.objects.filter(user=obj, product__is_product_group=True).exists()

    def get_has_product_members(self, obj: User) -> bool:
        return Product_Member.objects.filter(user=obj, product__is_product_group=False).exists()

    def get_has_api_tokens(self, obj: User) -> bool:
        return get_api_tokens_for_user(obj).exists()

    def get_has_instance_permissions(self, obj: User) -> bool:
        return Instance_Permission.objects.filter(user=obj).exists()

    def get_has_product_notifications(self, obj: User) -> bool:
        return Product_Notification.objects.filter(user=obj).exists()


class UserUpdateSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "full_name",
            "email",
            "is_active",
            "is_superuser",
            "is_external",
            "is_service_account",
            "instance_role",
        ]

    def validate_is_external(self, value: bool) -> bool:
        if value and self.instance and Instance_Permission.objects.filter(user=self.instance).exists():
            raise ValidationError("User has instance permissions, remove them before making the user external")
        return value

    def validate_is_service_account(self, value: bool) -> bool:
        if self.instance and value != self.instance.is_service_account:
            raise ValidationError("Cannot be changed after the user has been created")
        return value

    def validate(self, attrs: dict) -> dict:
        instance_role = attrs.get("instance_role")
        if instance_role is not None:
            is_service_account = attrs.get(
                "is_service_account", self.instance.is_service_account if self.instance else False
            )
            if not is_service_account:
                raise ValidationError("Only service accounts can have an instance role")
            if instance_role == Roles.Owner:
                raise ValidationError("Owner cannot be an instance role")
            if not Roles.has_value(instance_role):
                raise ValidationError("Not a valid role")
        return attrs

    def create(self, validated_data: dict[str, Any]) -> User:
        if validated_data.get("is_service_account"):
            validated_data["password"] = make_password(None)
        user = super().create(validated_data)
        product_invitation_accept(user)
        return user


class UserPasswordSerializer(Serializer):
    current_password = CharField(max_length=255, required=False, trim_whitespace=False)
    new_password_1 = CharField(max_length=255, required=True, trim_whitespace=False)
    new_password_2 = CharField(max_length=255, required=True, trim_whitespace=False)


class UserPasswortRulesSerializer(Serializer):
    password_rules = CharField()


class AuthorizationGroupSerializer(ModelSerializer):
    has_product_group_members = SerializerMethodField()
    has_product_members = SerializerMethodField()
    has_users = SerializerMethodField()
    has_instance_permissions = SerializerMethodField()
    is_manager = SerializerMethodField()

    class Meta:
        model = Authorization_Group
        exclude = ["users"]

    def get_has_instance_permissions(self, obj: Authorization_Group) -> bool:
        user = get_current_user()
        if user is not None and user.is_external:
            return False
        return obj.instance_permissions.exists()

    def get_has_product_group_members(self, obj: Authorization_Group) -> bool:
        return Product_Authorization_Group_Member.objects.filter(
            authorization_group=obj, product__is_product_group=True
        ).exists()

    def get_has_product_members(self, obj: Authorization_Group) -> bool:
        return Product_Authorization_Group_Member.objects.filter(
            authorization_group=obj, product__is_product_group=False
        ).exists()

    def get_has_users(self, obj: Authorization_Group) -> bool:
        return Authorization_Group_Member.objects.filter(authorization_group=obj).exists()

    def get_is_manager(self, obj: Authorization_Group) -> bool:
        # Only superusers can manage authorization groups with instance permissions
        if obj.instance_permissions.exists():
            return False
        user = get_current_user()
        return Authorization_Group_Member.objects.filter(authorization_group=obj, user=user, is_manager=True).exists()


class AuthorizationGroupNameSerializer(ModelSerializer):
    class Meta:
        model = Authorization_Group
        fields = ["id", "name"]


class AuthorizationGroupListSerializer(ModelSerializer):
    class Meta:
        model = Authorization_Group
        exclude = ["users"]


class AuthorizationGroupMemberSerializer(ModelSerializer):
    authorization_group_data = AuthorizationGroupListSerializer(
        source="authorization_group",
        read_only=True,
    )
    user_data = UserListSerializer(source="user", read_only=True)

    class Meta:
        model = Authorization_Group_Member
        fields = "__all__"

    def validate(self, attrs: dict) -> dict:
        self.instance: Authorization_Group_Member
        data_authorization_group: Optional[Authorization_Group] = attrs.get("authorization_group")
        data_user = attrs.get("user")

        if self.instance is not None and (
            (data_authorization_group and data_authorization_group != self.instance.authorization_group)
            or (data_user and data_user != self.instance.user)
        ):
            raise ValidationError("Authorization group and user cannot be changed")

        if self.instance is None:
            if data_authorization_group is None:
                raise ValidationError("Authorization group is required")
            if data_user is None:
                raise ValidationError("User is required")

            authorization_group_member = get_authorization_group_member(data_authorization_group, data_user)
            if authorization_group_member:
                raise ValidationError(
                    f"Authorization group member {data_authorization_group} / {data_user} already exists"
                )

        return attrs


class InstancePermissionSerializer(ModelSerializer):
    class Meta:
        model = Instance_Permission
        fields = "__all__"

    def validate_area(self, area: int) -> int:
        if area not in Instance_Areas:
            raise ValidationError(f"Area {area} does not exist")
        return area

    def validate_role(self, role: int) -> int:
        if role not in Instance_Roles:
            raise ValidationError(f"Role {role} does not exist")
        return role

    def validate(self, attrs: dict) -> dict:
        self.instance: Instance_Permission
        if self.instance is not None and any(
            field in attrs and attrs[field] != getattr(self.instance, field)
            for field in ("user", "authorization_group", "area")
        ):
            raise ValidationError("User, authorization group and area cannot be changed")

        if self.instance is None:
            # Both are nullable, so DRF defaults them to None on create
            if (attrs["user"] is None) == (attrs["authorization_group"] is None):
                raise ValidationError("Either user or authorization group must be set")
            if attrs["user"] and attrs["user"].is_external:
                raise ValidationError("External users cannot have instance permissions")

        # Both fields are required on create, a partial update takes the missing ones from the instance
        area = Instance_Areas(attrs["area"] if "area" in attrs else self.instance.area)
        role = Instance_Roles(attrs["role"] if "role" in attrs else self.instance.role)
        if role not in get_instance_roles_with_permissions()[area]:
            raise ValidationError(f"Role {role.name} is not available for {area.name.replace('_', ' ')}")

        return super().validate(attrs)


class UserSettingsSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = [
            "setting_theme",
            "setting_list_size",
            "setting_package_info_preference",
            "setting_metrics_timespan",
            "setting_rows_per_page",
            "setting_hidden_observation_columns",
            "email",
            "notification_email_active",
            "notification_ms_teams_active",
            "notification_slack_active",
            "notification_ms_teams_webhook",
            "notification_slack_webhook",
        ]

    def validate_setting_hidden_observation_columns(self, value: str) -> str:
        columns = get_comma_separated_as_list(value)
        for column in columns:
            if column not in ObservationColumn.OPTIONAL_COLUMNS:
                raise ValidationError(f"Invalid column {column}")

        return ",".join(columns)

    def validate(self, attrs: dict) -> dict:
        self.instance: User

        if self.instance.is_oidc_user and "email" in attrs and attrs["email"] != self.instance.email:
            raise ValidationError({"email": "Cannot be changed for an OIDC user"})

        # A channel can only be activated when its email address or webhook URL is set, either by
        # this request or before it. Only the channels this request switches on are checked,
        # otherwise a user without an email address could not save any settings at all, because
        # notification_email_active is switched on by default.
        for active_field, value_field, value_name in (
            ("notification_email_active", "email", "an email address"),
            ("notification_ms_teams_active", "notification_ms_teams_webhook", "a webhook"),
            ("notification_slack_active", "notification_slack_webhook", "a webhook"),
        ):
            if attrs.get(active_field) and not attrs.get(value_field, getattr(self.instance, value_field)):
                raise ValidationError({active_field: f"Cannot be activated without {value_name}"})

        return attrs


class AuthenticationRequestSerializer(Serializer):
    username = CharField(max_length=150, required=True)
    password = CharField(max_length=255, required=True, trim_whitespace=False)


class AuthenticationResponseSerializer(Serializer):
    jwt = CharField()
    user = UserSerializer()


class ApiTokenSerializer(ModelSerializer):
    username = SerializerMethodField()
    product = SerializerMethodField()
    product_group = SerializerMethodField()

    class Meta:
        model = API_Token_Multiple
        fields = ["id", "name", "user", "username", "product", "product_group", "expiration_date"]

    def get_username(self, obj: API_Token_Multiple) -> str:
        return obj.user.username

    def get_product(self, obj: API_Token_Multiple) -> Optional[int]:
        product = self._get_token_product(obj)
        return product.pk if product and not product.is_product_group else None

    def get_product_group(self, obj: API_Token_Multiple) -> Optional[int]:
        product = self._get_token_product(obj)
        return product.pk if product and product.is_product_group else None

    def _get_token_product(self, obj: API_Token_Multiple) -> Optional[Product]:
        product_id = get_product_id_from_api_token_user_name(obj.user.username)
        if not product_id:
            return None
        product_member = (
            Product_Member.objects.filter(user=obj.user, product_id=product_id).select_related("product").first()
        )
        return product_member.product if product_member else None


class ApiTokenCreateRequestSerializer(Serializer):
    # username and password are only needed if the request is not authenticated
    # with an OIDC token in the Authorization header.
    username = CharField(max_length=150, required=False)
    password = CharField(max_length=255, required=False, trim_whitespace=False)
    name = CharField(max_length=255, required=True)
    expiration_date = DateField(required=False, allow_null=True)
    user = IntegerField(
        required=False,
        min_value=1,
        help_text="Id of a service account whose API token is managed, only for superusers",
    )

    def validate_expiration_date(self, expiration_date: Optional[date]) -> Optional[date]:
        if expiration_date and expiration_date < date.today():
            raise ValidationError("Expiration date cannot be in the past")
        return expiration_date


class ApiTokenCreateResponseSerializer(Serializer):
    token = CharField()


class ApiTokenRevokeRequestSerializer(Serializer):
    # username and password are only needed if the request is not authenticated
    # with an OIDC token in the Authorization header.
    username = CharField(max_length=150, required=False)
    password = CharField(max_length=255, required=False, trim_whitespace=False)
    name = CharField(max_length=255, required=True)
    user = IntegerField(
        required=False,
        min_value=1,
        help_text="Id of a service account whose API token is managed, only for superusers",
    )
