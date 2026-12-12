import logging
import unicodedata
from dataclasses import dataclass
from typing import Any, Optional

from django.contrib.auth import authenticate as django_authenticate
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    MinimumLengthValidator,
    NumericPasswordValidator,
    UserAttributeSimilarityValidator,
    password_validators_help_texts,
    validate_password,
)
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import QuerySet
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.mixins import ListModelMixin, RetrieveModelMixin
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView
from rest_framework.viewsets import GenericViewSet, ModelViewSet

from application.access_control.api.filters import (
    ApiTokenFilter,
    AuthorizationGroupFilter,
    AuthorizationGroupMemberFilter,
    InstancePermissionFilter,
    UserFilter,
)
from application.access_control.api.permissions import (
    UserHasAuthorizationGroupMemberPermission,
    UserHasAuthorizationGroupPermission,
    UserHasSuperuserPermission,
)
from application.access_control.api.serializers import (
    ApiTokenCreateRequestSerializer,
    ApiTokenCreateResponseSerializer,
    ApiTokenRevokeRequestSerializer,
    ApiTokenSerializer,
    AuthenticationRequestSerializer,
    AuthenticationResponseSerializer,
    AuthorizationGroupMemberSerializer,
    AuthorizationGroupNameSerializer,
    AuthorizationGroupSerializer,
    InstancePermissionSerializer,
    UserListSerializer,
    UserListSuperuserSerializer,
    UserNameSerializer,
    UserPasswordSerializer,
    UserPasswortRulesSerializer,
    UserSerializer,
    UserSettingsSerializer,
    UserUpdateSerializer,
)
from application.access_control.models import (
    API_Token_Multiple,
    Authorization_Group,
    Authorization_Group_Member,
    Instance_Permission,
    JWT_Secret,
    User,
)
from application.access_control.queries.api_token import get_api_tokens
from application.access_control.queries.authorization_group import (
    get_authorization_groups,
)
from application.access_control.queries.authorization_group_member import (
    get_authorization_group_members,
)
from application.access_control.queries.instance_permission import (
    get_instance_permission_list,
)
from application.access_control.queries.user import (
    get_user_by_id,
    get_users,
    get_users_without_api_tokens,
)
from application.access_control.services.jwt_authentication import create_jwt
from application.access_control.services.oidc_reauthentication import (
    OIDCReauthenticationRequired,
    get_freshly_authenticated_oidc_user,
    has_oidc_bearer_header,
    oidc_is_configured,
)
from application.access_control.services.user_api_token import (
    create_user_api_token,
    revoke_user_api_token,
)
from application.commons.models import Settings
from application.commons.services.log_message import format_log_message

logger = logging.getLogger("secobserve.access_control")


# Counted per process in LocMemCache, which evicts entries when full; a shared cache backend counts across processes
class LoginRateThrottle(SimpleRateThrottle):
    scope = "login"

    def get_cache_key(self, request: Request, view: APIView) -> str | None:
        data = request.data
        username = data.get("username") if isinstance(data, dict) else None
        if not isinstance(username, str):
            return None
        # Variants that whitespace trimming or the database collation match to one user share one counter
        ident = (
            "".join(c for c in unicodedata.normalize("NFKD", username) if unicodedata.category(c) not in ("Mn", "Cf"))
            .strip()
            .casefold()
        )
        if not ident:
            return None
        return self.cache_format % {"scope": self.scope, "ident": ident}


class UserViewSet(ModelViewSet):
    serializer_class = UserSerializer
    filterset_class = UserFilter
    queryset = User.objects.none()
    permission_classes = (IsAuthenticated, UserHasSuperuserPermission)
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["full_name", "username"]

    def get_queryset(self) -> QuerySet[User]:
        if self.action == "list":
            return get_users_without_api_tokens()

        return get_users()

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        if self.action == "list":
            return UserListSuperuserSerializer if self.request.user.is_superuser else UserListSerializer
        if self.action in ["create", "update", "partial_update"]:
            return UserUpdateSerializer

        return super().get_serializer_class()

    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        instance: User = self.get_object()
        if instance == request.user:
            raise ValidationError("You cannot delete yourself")

        return super().destroy(request, *args, **kwargs)

    @extend_schema(methods=["GET"], responses={status.HTTP_200_OK: UserSerializer})
    @action(detail=False, methods=["get"])
    def me(self, request: Request) -> Response:
        serializer = UserSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        methods=["PATCH"],
        request=UserSettingsSerializer,
        responses={status.HTTP_200_OK: UserSerializer},
    )
    @action(detail=False, methods=["patch"])
    def my_settings(self, request: Request) -> Response:
        user = request.user
        if isinstance(user, AnonymousUser):
            raise PermissionDenied("You must be authenticated to change settings")

        # The serializer needs the user, its validations compare the request with the stored settings
        request_serializer = UserSettingsSerializer(instance=user, data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        setting_theme = request_serializer.validated_data.get("setting_theme")
        setting_list_size = request_serializer.validated_data.get("setting_list_size")
        setting_package_info_preference = request_serializer.validated_data.get("setting_package_info_preference")
        setting_metrics_timespan = request_serializer.validated_data.get("setting_metrics_timespan")
        setting_rows_per_page = request_serializer.validated_data.get("setting_rows_per_page")

        if setting_theme:
            user.setting_theme = setting_theme
        if setting_list_size:
            user.setting_list_size = setting_list_size
        if setting_package_info_preference:
            user.setting_package_info_preference = setting_package_info_preference
        if setting_metrics_timespan:
            user.setting_metrics_timespan = setting_metrics_timespan
        if setting_rows_per_page:
            user.setting_rows_per_page = setting_rows_per_page

        # These settings are checked for presence instead of truthiness,
        # otherwise they could not be cleared or switched off
        validated_data = request_serializer.validated_data
        if "email" in validated_data:
            user.email = validated_data["email"]
        for field in (
            "setting_hidden_observation_columns",
            "notification_ms_teams_webhook",
            "notification_slack_webhook",
            "notification_email_active",
            "notification_ms_teams_active",
            "notification_slack_active",
        ):
            if field in validated_data:
                setattr(user, field, validated_data[field])

        user.save()

        response_serializer = UserSerializer(request.user)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        methods=["PATCH"],
        request=UserPasswordSerializer,
        responses={status.HTTP_204_NO_CONTENT: None},
    )
    @action(detail=True, methods=["patch"])
    def change_password(self, request: Request, pk: int = None) -> Response:  # pylint: disable=unused-argument
        # pk is not used, but it is required to match the action signature
        request_serializer = UserPasswordSerializer(data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        instance: User = self.get_object()
        current_password = request_serializer.validated_data.get("current_password")
        new_password_1 = request_serializer.validated_data.get("new_password_1")
        new_password_2 = request_serializer.validated_data.get("new_password_2")

        if not request.user.is_superuser and request.user.pk != instance.pk:
            raise PermissionDenied("You are not allowed to change other users' passwords")

        if not instance.has_usable_password() or instance.is_oidc_user:
            raise ValidationError("User's password cannot be changed")

        if new_password_1 != new_password_2:
            raise ValidationError("The new passwords do not match")

        if not django_authenticate(
            username=request.user.username,
            password=current_password,
        ):
            raise ValidationError("Current password is incorrect")

        try:
            validate_password(new_password_1, instance, self._get_password_validators())
        except DjangoValidationError as e:
            raise ValidationError(e.messages)  # pylint: disable=raise-missing-from
            # The DjangoValidationError itself is not relevant and must not be re-raised

        instance.set_password(new_password_1)
        instance.save()

        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        methods=["GET"],
        request=None,
        responses={status.HTTP_200_OK: UserPasswortRulesSerializer},
    )
    @action(detail=False, methods=["get"])
    def password_rules(self, request: Request) -> Response:

        @dataclass
        class PasswordRules:
            password_rules: str

        password_rules_list = password_validators_help_texts(self._get_password_validators())
        password_rules_list = [s.replace("Your password", "The password") for s in password_rules_list]
        password_rules = PasswordRules("- " + "\n- ".join(password_rules_list))
        response_serializer = UserPasswortRulesSerializer(password_rules)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    def _get_password_validators(self) -> list[Any]:
        validators: list[Any] = []
        settings = Settings.load()
        validators.append(MinimumLengthValidator(min_length=settings.password_validator_minimum_length))
        if settings.password_validator_common_passwords:
            validators.append(CommonPasswordValidator())
        if settings.password_validator_attribute_similarity:
            validators.append(UserAttributeSimilarityValidator())
        if settings.password_validator_not_numeric:
            validators.append(NumericPasswordValidator())

        return validators


class UserNameViewSet(GenericViewSet, ListModelMixin, RetrieveModelMixin):
    serializer_class = UserNameSerializer
    filterset_class = UserFilter
    queryset = User.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["full_name", "username"]

    def get_queryset(self) -> QuerySet[User]:
        if self.action == "list":
            return get_users_without_api_tokens()

        return get_users()


class AuthorizationGroupNameViewSet(GenericViewSet, ListModelMixin, RetrieveModelMixin):
    serializer_class = AuthorizationGroupNameSerializer
    filterset_class = AuthorizationGroupFilter
    queryset = Authorization_Group.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name"]

    def get_queryset(self) -> QuerySet[Authorization_Group]:
        return get_authorization_groups()


class AuthorizationGroupViewSet(ModelViewSet):
    serializer_class = AuthorizationGroupSerializer
    filterset_class = AuthorizationGroupFilter
    queryset = Authorization_Group.objects.none()
    permission_classes = (IsAuthenticated, UserHasAuthorizationGroupPermission)
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name"]

    def get_queryset(self) -> QuerySet[Authorization_Group]:
        return get_authorization_groups()


class AuthorizationGroupMemberViewSet(ModelViewSet):
    serializer_class = AuthorizationGroupMemberSerializer
    filterset_class = AuthorizationGroupMemberFilter
    queryset = Authorization_Group_Member.objects.none()
    permission_classes = (IsAuthenticated, UserHasAuthorizationGroupMemberPermission)

    def get_queryset(self) -> QuerySet[Authorization_Group_Member]:
        return get_authorization_group_members()


class InstancePermissionViewSet(ModelViewSet):
    serializer_class = InstancePermissionSerializer
    filterset_class = InstancePermissionFilter
    queryset = Instance_Permission.objects.none()
    # Users can see their own instance permissions, only superusers can change them
    permission_classes = (IsAuthenticated, UserHasSuperuserPermission)

    def get_queryset(self) -> QuerySet[Instance_Permission]:
        return get_instance_permission_list()


class ApiTokenViewSet(ListModelMixin, GenericViewSet):
    serializer_class = ApiTokenSerializer
    filterset_class = ApiTokenFilter
    permission_classes = (IsAuthenticated,)
    queryset = API_Token_Multiple.objects.none()

    def get_queryset(self) -> QuerySet[API_Token_Multiple]:
        return get_api_tokens().select_related("user")


class UserAPITokenCreateView(APIView):
    authentication_classes = []
    throttle_classes = [*APIView.throttle_classes, LoginRateThrottle]
    permission_classes = []

    @extend_schema(
        request=ApiTokenCreateRequestSerializer,
        responses={status.HTTP_201_CREATED: ApiTokenCreateResponseSerializer},
        description="Either `username` and `password` or an OIDC token in the `Authorization` header "
        "are needed to authenticate the user. The OIDC authentication must not be older than the "
        "maximum authentication age configured in the settings. Superusers can pass `user` to manage "
        "the API tokens of a service account.",
    )
    def post(self, request: Request) -> Response:
        request_serializer = ApiTokenCreateRequestSerializer(data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        try:
            caller = _get_api_token_user(request, request_serializer.validated_data)
        except OIDCReauthenticationRequired as e:
            return _reauthentication_response(e)

        user = _get_token_owner(caller, request_serializer.validated_data.get("user"))
        name = request_serializer.validated_data.get("name")
        expiration_date = request_serializer.validated_data.get("expiration_date")

        try:
            token = create_user_api_token(user, name, expiration_date)
        except ValidationError as e:
            response = Response(status=status.HTTP_400_BAD_REQUEST)
            message = str(e) if user == caller else f"{e} (API token for {user.username})"
            logger.warning(format_log_message(message=message, username=caller.username, response=response))
            raise

        response = Response({"token": token}, status=status.HTTP_201_CREATED)
        message = "API token created" if user == caller else f"API token created for {user.username}"
        logger.info(format_log_message(message=message, username=caller.username, response=response))
        return response


class UserAPITokenRevokeView(APIView):
    authentication_classes = []
    throttle_classes = [*APIView.throttle_classes, LoginRateThrottle]
    permission_classes = []

    @extend_schema(
        request=ApiTokenRevokeRequestSerializer,
        responses={status.HTTP_204_NO_CONTENT: None},
        description="Either `username` and `password` or an OIDC token in the `Authorization` header "
        "are needed to authenticate the user. The OIDC authentication must not be older than the "
        "maximum authentication age configured in the settings. Superusers can pass `user` to manage "
        "the API tokens of a service account.",
    )
    def post(self, request: Request) -> Response:
        request_serializer = ApiTokenRevokeRequestSerializer(data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        try:
            caller = _get_api_token_user(request, request_serializer.validated_data)
        except OIDCReauthenticationRequired as e:
            return _reauthentication_response(e)

        user = _get_token_owner(caller, request_serializer.validated_data.get("user"))
        name = request_serializer.validated_data.get("name")

        revoke_user_api_token(user, name)

        response = Response(status=status.HTTP_204_NO_CONTENT)
        message = "API token revoked" if user == caller else f"API token revoked for {user.username}"
        logger.info(format_log_message(message=message, username=caller.username, response=response))
        return response


class AuthenticateView(APIView):
    authentication_classes = []
    throttle_classes = [*APIView.throttle_classes, LoginRateThrottle]
    permission_classes = []

    @extend_schema(
        request=AuthenticationRequestSerializer,
        responses={status.HTTP_200_OK: AuthenticationResponseSerializer},
    )
    def post(self, request: Request) -> Response:
        request_serializer = AuthenticationRequestSerializer(data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        user = _get_authenticated_user(request_serializer.validated_data)

        jwt = create_jwt(user)

        user_serializer = UserSerializer(user)
        response = Response({"jwt": jwt, "user": user_serializer.data})
        logger.info(format_log_message(message="User authenticated", username=user.username, response=response))
        return response


class JWTSecretResetView(APIView):
    permission_classes = [IsAuthenticated, UserHasSuperuserPermission]

    @extend_schema(
        request=None,
        responses={status.HTTP_204_NO_CONTENT: None},
    )
    def post(self, request: Request) -> Response:
        jwt_secret = JWT_Secret(secret=JWT_Secret.create_secret())
        jwt_secret.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


def _get_authenticated_user(data: dict[str, Any]) -> User:
    username = data.get("username")
    password = data.get("password")

    user: User = django_authenticate(username=username, password=password)  # type: ignore[assignment]
    if not user or user.is_service_account:
        raise PermissionDenied("Invalid credentials")

    return user


def _get_api_token_user(request: Request, data: dict[str, Any]) -> User:
    """Authenticate the user of a request to create or revoke a user API token.

    Users without a usable password, e.g. users authenticated with OIDC, cannot provide
    a password. For them a recent authentication at the OIDC provider is the proof of
    identity instead.
    """

    if not (oidc_is_configured() and has_oidc_bearer_header(request)):
        return _get_authenticated_user(data)

    user, payload = get_freshly_authenticated_oidc_user(request)

    username = data.get("username")
    if username and username != user.username:
        raise ValidationError("Username does not match the authenticated user")

    # The user has been authenticated manually, because the view has no authentication
    # classes. Setting it in the request makes it available for logging.
    request.user = user
    request.auth = payload

    return user


def _get_token_owner(caller: User, user_id: Optional[int]) -> User:
    if user_id is None or user_id == caller.pk:
        return caller

    if not caller.is_superuser:
        raise PermissionDenied("Only superusers can manage API tokens of other users")

    owner = get_user_by_id(user_id)
    if owner is None:
        raise ValidationError("User does not exist")
    if not owner.is_service_account:
        raise ValidationError("API tokens can only be managed for service accounts")

    return owner


def _reauthentication_response(exception: OIDCReauthenticationRequired) -> Response:
    response = Response(
        {"message": exception.message, "code": exception.code},
        status=status.HTTP_403_FORBIDDEN,
    )
    logger.warning(format_log_message(message=exception.message, username=exception.username, response=response))
    return response
