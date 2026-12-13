import functools
import hashlib
import json
import os
import re
from typing import Optional

import requests
from django.core.cache import cache
from django.db import IntegrityError, transaction
from jwt.api_jwt import decode
from jwt.exceptions import PyJWTError
from jwt.jwks_client import PyJWKClient
from jwt.types import Options
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from application.access_control.models import Authorization_Group, User
from application.access_control.queries.user import get_user_by_username
from application.access_control.services.oidc_login_allowed_groups import (
    OIDCLoginNotAllowed,
    oidc_login_allowed,
)
from application.commons.models import Settings
from application.core.services.product_invitation import product_invitation_accept

OIDC_PREFIX = "Bearer"
ALGORITHMS = ["RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA"]


@functools.cache
def _get_jwks_client(jwks_uri: str) -> PyJWKClient:
    # PyJWKClient caches the keys in the instance, a new instance per request would fetch them every time
    return PyJWKClient(jwks_uri)


class OIDCAuthentication(BaseAuthentication):
    def authenticate(self, request: Request) -> Optional[tuple[User, dict]]:
        auth = get_authorization_header(request).split()
        if not auth:
            return None

        if len(auth) == 1:
            raise AuthenticationFailed("Invalid token header: No credentials provided.")

        if len(auth) > 2:
            raise AuthenticationFailed("Invalid token header: Token string should not contain spaces.")

        try:
            auth_prefix = auth[0].decode("UTF-8")
            auth_token = auth[1].decode("UTF-8")
        except UnicodeDecodeError as e:
            raise AuthenticationFailed(
                "Invalid token header: Token string should not contain invalid characters."
            ) from e

        if auth_prefix.lower() != OIDC_PREFIX.lower():
            # Authorization header is possibly for another backend
            return None

        validated_jwt = self._validate_jwt(auth_token)
        if not validated_jwt:
            raise AuthenticationFailed("Invalid token.")

        user, payload = validated_jwt

        if not user.is_active:
            raise AuthenticationFailed("User is deactivated.")

        return (user, payload)

    def authenticate_header(self, request: Request) -> str:
        return OIDC_PREFIX

    def _validate_jwt(self, token: str) -> Optional[tuple[User, dict]]:
        settings = Settings.load()
        try:
            jwks_uri, discovered_issuer = self._get_openid_configuration()
            jwks_client = _get_jwks_client(jwks_uri)
            signing_key = jwks_client.get_signing_key_from_jwt(token)
            options = Options(
                verify_signature=True,
                verify_aud=True,
                strict_aud=settings.oidc_strict_audience,
                require=["exp", "iss"],
                verify_iat=True,
                verify_exp=True,
                verify_nbf=True,
            )
            try:
                payload = decode(
                    jwt=token,
                    options=options,
                    key=signing_key.key,
                    algorithms=ALGORITHMS,
                    audience=os.environ["OIDC_CLIENT_ID"],
                    issuer=self._get_issuer(discovered_issuer),
                    leeway=settings.oidc_clock_skew,
                )
            except (TypeError, ValueError) as e:
                # PyJWT raises these when the key type does not fit the algorithm in the token header
                raise AuthenticationFailed(str(e)) from e
            username = payload.get(os.environ["OIDC_USERNAME"])
            if not username:
                raise AuthenticationFailed("No username found in JWT")
            if not oidc_login_allowed(self._get_groups_from_token(payload)):
                raise OIDCLoginNotAllowed()
            user = get_user_by_username(username)
            if user and user.is_service_account:
                raise AuthenticationFailed("Service accounts cannot sign in with OpenID Connect")
            if user:
                user = self._check_user_change(user, payload)
                return user, payload
            return self._create_user(username, payload), payload
        except PyJWTError as e:
            raise AuthenticationFailed(str(e)) from e

    def _get_openid_configuration(self) -> tuple[str, str]:
        openid_configuration = cache.get("oidc_configuration")
        if not openid_configuration:
            response = requests.request(
                method="GET",
                url=f"{os.environ['OIDC_AUTHORITY']}/.well-known/openid-configuration",
                timeout=60,
            )
            response.raise_for_status()
            response_json = response.json()
            openid_configuration = (response_json.get("jwks_uri", ""), response_json.get("issuer", ""))
            if not openid_configuration[0]:
                raise AuthenticationFailed("No jwks_uri found in OpenID configuration")
            cache.set("oidc_configuration", openid_configuration, timeout=5 * 60)

        return openid_configuration

    def _get_issuer(self, discovered_issuer: str) -> str:
        # OIDC_ISSUER is needed when the backend reaches the OIDC provider with
        # another URL than the browser, because the issuer reflects the browser's URL
        issuer = os.environ.get("OIDC_ISSUER") or discovered_issuer
        if not issuer:
            raise AuthenticationFailed("No issuer found in OpenID configuration and OIDC_ISSUER is not set")
        return issuer

    def _create_user(self, username: str, payload: dict) -> User:
        user = User(username=username, first_name="", last_name="", email="")
        if os.environ.get("OIDC_EMAIL"):
            user.email = payload[os.environ["OIDC_EMAIL"]]
        if os.environ.get("OIDC_FULL_NAME"):
            user.full_name = payload[os.environ["OIDC_FULL_NAME"]]
        if os.environ.get("OIDC_FIRST_NAME"):
            user.first_name = payload[os.environ["OIDC_FIRST_NAME"]]
        if os.environ.get("OIDC_LAST_NAME"):
            user.last_name = payload[os.environ["OIDC_LAST_NAME"]]
        user.oidc_groups_hash = self._get_groups_hash(payload)
        user.is_oidc_user = True
        user.is_active = True

        settings = Settings.load()
        if settings.internal_users and user.email:
            user.is_external = True
            for internal_user in settings.internal_users.split(","):
                internal_user = internal_user.strip()
                if re.match(internal_user, user.email):
                    user.is_external = False
                    break
        else:
            user.is_external = False

        try:
            with transaction.atomic():
                user.save()
                self._synchronize_groups(user, payload)
                # An email the IdP marks as unverified must not grant the memberships of invitations
                if payload.get("email_verified") is not False:
                    product_invitation_accept(user)
            return user
        except IntegrityError as e:
            # User was most likely created by another request
            existing_user = get_user_by_username(username)
            if not existing_user:
                raise e
            if existing_user.is_service_account:
                raise AuthenticationFailed("Service accounts cannot sign in with OpenID Connect") from e
            return existing_user

    def _check_user_change(self, user: User, payload: dict) -> User:
        user_changed = False
        if os.environ.get("OIDC_EMAIL") and user.email != payload[os.environ["OIDC_EMAIL"]]:
            user.email = payload[os.environ["OIDC_EMAIL"]]
            user_changed = True
        if os.environ.get("OIDC_FULL_NAME") and user.full_name != payload[os.environ["OIDC_FULL_NAME"]]:
            user.full_name = payload[os.environ["OIDC_FULL_NAME"]]
            user_changed = True
        if os.environ.get("OIDC_FIRST_NAME") and user.first_name != payload[os.environ["OIDC_FIRST_NAME"]]:
            user.first_name = payload[os.environ["OIDC_FIRST_NAME"]]
            user_changed = True
        if os.environ.get("OIDC_LAST_NAME") and user.last_name != payload[os.environ["OIDC_LAST_NAME"]]:
            user.last_name = payload[os.environ["OIDC_LAST_NAME"]]
            user_changed = True
        groups_hash = self._get_groups_hash(payload)
        if user.oidc_groups_hash != groups_hash:
            user.oidc_groups_hash = groups_hash
            self._synchronize_groups(user, payload)
            user_changed = True
        if not user.is_oidc_user:
            user.is_oidc_user = True
            user_changed = True
        if user.has_usable_password():
            user.set_unusable_password()
            user_changed = True

        if user_changed:
            user.save()
        return user

    def _get_groups_from_token(self, payload: dict) -> list:
        if not os.environ.get("OIDC_GROUPS"):
            return []

        groups = payload.get(os.environ["OIDC_GROUPS"])

        if not groups:
            return []

        if isinstance(groups, str):
            groups = [groups]

        if not isinstance(groups, list):
            return []

        return sorted(groups)

    def _get_groups_hash(self, payload: dict) -> str:
        groups = self._get_groups_from_token(payload)
        if groups:
            return hashlib.sha256(json.dumps(groups).encode("UTF-8")).hexdigest()
        return ""

    def _synchronize_groups(self, user: User, payload: dict) -> None:
        oidc_groups = self._get_groups_from_token(payload)
        # Memberships that stay are kept, removing and adding them again would reset is_manager
        # Only actual memberships, remove() would record a removal for non-members in the audit trail as well
        groups = (
            Authorization_Group.objects.filter(users=user).exclude(oidc_group="").exclude(oidc_group__in=oidc_groups)
        )
        for group in groups:
            group.users.remove(user)

        authorization_groups = Authorization_Group.objects.filter(oidc_group__in=oidc_groups)
        for authorization_group in authorization_groups:
            user.authorization_groups.add(authorization_group)
