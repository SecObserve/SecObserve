import logging
from datetime import date, datetime, timedelta
from typing import Any, Optional

from django.db import DatabaseError
from django.db.models import Q
from django.http import HttpRequest, HttpResponse
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from application.access_control.models import API_Token_Multiple, User
from application.access_control.queries.api_token import get_api_token_by_digest
from application.access_control.services.legacy_api_token import (
    validate_legacy_api_token,
)
from application.access_control.services.user_api_token import get_api_token_digest
from application.commons.services.global_request import get_current_request
from application.commons.services.log_message import format_log_message

logger = logging.getLogger("secobserve.access_control")

API_TOKEN_PREFIX = "APIToken"  # nosec B105

# A token that is used in short succession is not written to the database with every request
LAST_USED_INTERVAL = timedelta(minutes=1)

LAST_USED_TO_STORE = "secobserve_api_token_last_used_to_store"


class APITokenAuthentication(BaseAuthentication):
    def authenticate(self, request: Request) -> Optional[tuple[User, None]]:
        authentication_header = get_authorization_header(request).split()

        if not authentication_header:
            return None

        if len(authentication_header) == 1:
            raise AuthenticationFailed("Invalid token header: No credentials provided.")

        if len(authentication_header) > 2:
            raise AuthenticationFailed("Invalid token header: Token string should not contain spaces.")

        try:
            auth_prefix = authentication_header[0].decode("UTF-8")
            auth_token = authentication_header[1].decode("UTF-8")
        except UnicodeDecodeError as e:
            raise AuthenticationFailed(
                "Invalid token header: Token string should not contain invalid characters."
            ) from e

        if auth_prefix.lower() != API_TOKEN_PREFIX.lower():
            # Authorization header is possibly for another backend
            return None

        api_token = self._validate_api_token(auth_token)
        if not api_token:
            raise AuthenticationFailed("Invalid API token.")

        if not api_token.user.is_active:
            raise AuthenticationFailed("User is deactivated.")

        if api_token.expiration_date and api_token.expiration_date < date.today():
            raise AuthenticationFailed("API token has expired.")

        _store_last_used_after_request(api_token)

        return (api_token.user, None)

    def authenticate_header(self, request: Request) -> str:
        return API_TOKEN_PREFIX

    def _validate_api_token(self, api_token: str) -> Optional[API_Token_Multiple]:
        return get_api_token_by_digest(get_api_token_digest(api_token)) or validate_legacy_api_token(api_token)


def _store_last_used_after_request(api_token: API_Token_Multiple) -> None:
    now = timezone.now()
    if api_token.last_used and now - api_token.last_used < LAST_USED_INTERVAL:
        return

    request = get_current_request()
    if request:
        # The transaction of the request might be rolled back or lock the API token during a long running import
        setattr(request, LAST_USED_TO_STORE, (api_token.pk, now))


def _store_last_used(pk: int, last_used: datetime) -> None:
    # Another request might have stored its use since the authentication
    API_Token_Multiple.objects.filter(
        Q(last_used__isnull=True) | Q(last_used__lte=last_used - LAST_USED_INTERVAL), pk=pk
    ).update(last_used=last_used)


class APITokenLastUsedMiddleware:
    def __init__(self, get_response: Any) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # Middleware runs outside of the transaction of ATOMIC_REQUESTS.
        response = self.get_response(request)

        last_used_to_store = getattr(request, LAST_USED_TO_STORE, None)
        if last_used_to_store:
            try:
                _store_last_used(*last_used_to_store)
            except DatabaseError as e:
                # The request itself is finished, it must not fail because of this
                logger.warning(format_log_message(message="Last use of API token could not be stored", exception=e))

        return response
