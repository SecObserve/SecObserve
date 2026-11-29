import logging
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from django.db import DatabaseError
from django.http import HttpRequest, HttpResponse
from rest_framework.exceptions import Throttled

from application.access_control.models import API_Token_Multiple
from application.access_control.queries.api_token import get_legacy_api_tokens
from application.access_control.services.user_api_token import get_api_token_digest
from application.commons.services.global_request import get_current_request
from application.commons.services.log_message import format_log_message

logger = logging.getLogger("secobserve.access_control")

MAX_CONCURRENT_CHECKS = 3
MAX_FAILED_CHECKS = 10
FAILED_CHECKS_PERIOD = 60  # seconds

DIGEST_TO_STORE = "secobserve_api_token_digest_to_store"


class LegacyAPITokenLimiter:
    """
    Limits the checks of legacy API tokens per process. The limits do not depend on the client,
    because its address can be spoofed with the X-Forwarded-For header, and they are not stored
    in the cache, because LocMemCache evicts entries when it is full.
    """

    def __init__(self) -> None:
        self._slots = threading.BoundedSemaphore(MAX_CONCURRENT_CHECKS)
        self._lock = threading.Lock()
        self._failed_checks = 0
        self._period_start = 0.0

    @contextmanager
    def slot(self) -> Iterator[None]:
        # A request must not wait for a slot, waiting requests would occupy all threads of the process
        if not self._slots.acquire(blocking=False):
            raise Throttled(wait=1)
        try:
            self._check_failures()
            yield
        finally:
            self._slots.release()

    def add_failure(self) -> None:
        with self._lock:
            now = time.monotonic()
            if self._failed_checks == 0 or now - self._period_start >= FAILED_CHECKS_PERIOD:
                self._failed_checks = 0
                self._period_start = now
            self._failed_checks += 1

    def _check_failures(self) -> None:
        with self._lock:
            remaining = FAILED_CHECKS_PERIOD - (time.monotonic() - self._period_start)
            if self._failed_checks >= MAX_FAILED_CHECKS and remaining > 0:
                raise Throttled(wait=remaining)


legacy_api_token_limiter = LegacyAPITokenLimiter()


def validate_legacy_api_token(api_token: str) -> Optional[API_Token_Multiple]:
    """
    Tokens that have not been used since the digest was introduced can only be found by verifying
    the hashes one after the other, which is expensive. A token that is found gets its digest when
    the request is finished, even if the request fails, so later requests don't need this anymore.
    """
    legacy_api_tokens = get_legacy_api_tokens()
    if not legacy_api_tokens.exists():
        return None

    try:
        with legacy_api_token_limiter.slot():
            for legacy_api_token in legacy_api_tokens:
                if _verify(legacy_api_token.api_token_hash, api_token):
                    _store_digest_after_request(legacy_api_token.pk, get_api_token_digest(api_token))
                    return legacy_api_token
            legacy_api_token_limiter.add_failure()
    except Throttled:
        logger.warning(
            format_log_message(
                message="Too many checks of API tokens without digest",
                data={"api_tokens_without_digest": legacy_api_tokens.count()},
            )
        )
        raise

    return None


def _verify(api_token_hash: str, api_token: str) -> bool:
    try:
        return PasswordHasher().verify(api_token_hash, api_token)
    except VerificationError:
        return False
    except InvalidHashError:
        return False


def _store_digest_after_request(pk: int, api_token_digest: str) -> None:
    request = get_current_request()
    if request:
        # The transaction of the request is rolled back if the request fails, and it would
        # lock the API token until the end of the request, which might be a long running import.
        setattr(request, DIGEST_TO_STORE, (pk, api_token_digest))
    else:
        _store_digest(pk, api_token_digest)


def _store_digest(pk: int, api_token_digest: str) -> None:
    # Another request with the same token might have stored the digest already
    API_Token_Multiple.objects.filter(pk=pk, api_token_digest__isnull=True).update(api_token_digest=api_token_digest)


class LegacyAPITokenMiddleware:
    def __init__(self, get_response: Any) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # Middleware runs outside of the transaction of ATOMIC_REQUESTS.
        response = self.get_response(request)

        digest_to_store = getattr(request, DIGEST_TO_STORE, None)
        if digest_to_store:
            try:
                _store_digest(*digest_to_store)
            except DatabaseError as e:
                # The request itself is finished, the digest will be stored by a later request
                logger.warning(format_log_message(message="Digest of API token could not be stored", exception=e))

        return response
