import threading
from datetime import date, timedelta
from unittest.mock import patch

from argon2 import PasswordHasher
from django.db import DatabaseError
from rest_framework.exceptions import Throttled
from rest_framework.test import APIClient

from application.access_control.models import API_Token_Multiple, User
from application.access_control.services.api_token_authentication import (
    APITokenAuthentication,
)
from application.access_control.services.legacy_api_token import (
    FAILED_CHECKS_PERIOD,
    MAX_CONCURRENT_CHECKS,
    MAX_FAILED_CHECKS,
    LegacyAPITokenLimiter,
    validate_legacy_api_token,
)
from application.access_control.services.user_api_token import (
    create_user_api_token,
    get_api_token_digest,
)
from unittests.base_test_case import BaseTestCase

MODULE = "application.access_control.services.legacy_api_token"

# Tokens that were created before 2023-04-26 don't have the prefix api_token_
LEGACY_TOKEN = "x" * 32
# Cheap parameters, they are part of the hash
PASSWORD_HASHER = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)


class LegacyAPITokenTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()

        self.limiter = LegacyAPITokenLimiter()
        patcher = patch(f"{MODULE}.legacy_api_token_limiter", self.limiter)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.user = User.objects.create(username="legacy_user", is_superuser=True)

    def _create_legacy_token(self, **kwargs) -> API_Token_Multiple:
        values = {"user": self.user, "name": "legacy", "api_token_hash": PASSWORD_HASHER.hash(LEGACY_TOKEN)}
        return API_Token_Multiple.objects.create(**(values | kwargs))

    def _reach_failure_limit(self) -> None:
        for _ in range(MAX_FAILED_CHECKS):
            self.assertIsNone(validate_legacy_api_token("wrong"))


class TestValidateLegacyAPIToken(LegacyAPITokenTestCase):
    def test_no_legacy_tokens(self):
        create_user_api_token(self.user, "new", None)

        with patch(f"{MODULE}.PasswordHasher.verify") as verify_mock:
            for _ in range(MAX_FAILED_CHECKS + 1):
                self.assertIsNone(validate_legacy_api_token("wrong"))

        verify_mock.assert_not_called()

    def test_found_stores_digest(self):
        legacy_token = self._create_legacy_token()

        self.assertEqual(legacy_token, validate_legacy_api_token(LEGACY_TOKEN))

        legacy_token.refresh_from_db()
        self.assertEqual(get_api_token_digest(LEGACY_TOKEN), legacy_token.api_token_digest)

    def test_not_found(self):
        legacy_token = self._create_legacy_token()

        self.assertIsNone(validate_legacy_api_token("wrong"))

        legacy_token.refresh_from_db()
        self.assertIsNone(legacy_token.api_token_digest)

    def test_digest_already_stored_by_other_request(self):
        legacy_token = self._create_legacy_token()

        def verify(*args):
            API_Token_Multiple.objects.filter(pk=legacy_token.pk).update(api_token_digest="other")
            return True

        with patch(f"{MODULE}._verify", side_effect=verify):
            self.assertEqual(legacy_token, validate_legacy_api_token(LEGACY_TOKEN))

        legacy_token.refresh_from_db()
        self.assertEqual("other", legacy_token.api_token_digest)

    def test_invalid_hash_does_not_hide_valid_token(self):
        self._create_legacy_token(name="invalid", api_token_hash="hash")
        legacy_token = self._create_legacy_token()

        self.assertEqual(legacy_token, validate_legacy_api_token(LEGACY_TOKEN))

    def test_expiration(self):
        # The authentication rejects the token, see TestLegacyAPITokenRequests
        legacy_token = self._create_legacy_token(expiration_date=date.today() - timedelta(days=1))

        self.assertEqual(legacy_token, validate_legacy_api_token(LEGACY_TOKEN))

        legacy_token.refresh_from_db()
        self.assertEqual(get_api_token_digest(LEGACY_TOKEN), legacy_token.api_token_digest)

    def test_inactive_user(self):
        self.user.is_active = False
        self.user.save()
        legacy_token = self._create_legacy_token()

        # The authentication rejects the token, see TestLegacyAPITokenRequests
        self.assertEqual(legacy_token, validate_legacy_api_token(LEGACY_TOKEN))

        legacy_token.refresh_from_db()
        self.assertEqual(get_api_token_digest(LEGACY_TOKEN), legacy_token.api_token_digest)

    def test_failure_limit(self):
        self._create_legacy_token()
        self._reach_failure_limit()

        with patch(f"{MODULE}.PasswordHasher.verify") as verify_mock:
            with self.assertLogs("secobserve.access_control", level="WARNING") as logs:
                with self.assertRaises(Throttled) as e:
                    validate_legacy_api_token("wrong")
            verify_mock.assert_not_called()

        self.assertTrue(0 < e.exception.wait <= FAILED_CHECKS_PERIOD)
        self.assertIn("'data_api_tokens_without_digest': '1'", logs.output[0])

    def test_failure_limit_resets_after_period(self):
        legacy_token = self._create_legacy_token()
        with patch(f"{MODULE}.time.monotonic") as monotonic_mock:
            monotonic_mock.return_value = 1000.0
            self._reach_failure_limit()

            monotonic_mock.return_value = 1000.0 + FAILED_CHECKS_PERIOD - 1
            with self.assertRaises(Throttled):
                validate_legacy_api_token(LEGACY_TOKEN)

            monotonic_mock.return_value = 1000.0 + FAILED_CHECKS_PERIOD
            self.assertIsNone(validate_legacy_api_token("wrong"))
            self.assertEqual(legacy_token, validate_legacy_api_token(LEGACY_TOKEN))

    def test_success_is_no_failure(self):
        legacy_token = self._create_legacy_token()
        for _ in range(MAX_FAILED_CHECKS + 1):
            self.assertEqual(legacy_token, validate_legacy_api_token(LEGACY_TOKEN))
            API_Token_Multiple.objects.update(api_token_digest=None)

    def test_all_slots_in_use(self):
        legacy_token = self._create_legacy_token()
        slots = [self.limiter.slot() for _ in range(MAX_CONCURRENT_CHECKS)]
        for slot in slots:
            slot.__enter__()

        with self.assertRaises(Throttled):
            validate_legacy_api_token(LEGACY_TOKEN)

        slots[0].__exit__(None, None, None)
        self.assertEqual(legacy_token, validate_legacy_api_token(LEGACY_TOKEN))

    def test_slots_are_released(self):
        self._create_legacy_token()
        # More than the number of slots, with failed checks, exceeded limits and unexpected exceptions
        self._reach_failure_limit()
        for _ in range(MAX_CONCURRENT_CHECKS + 1):
            with self.assertRaises(Throttled) as e:
                validate_legacy_api_token("wrong")
            self.assertGreater(e.exception.wait, 1)

        self.limiter._failed_checks = 0
        with patch(f"{MODULE}._verify", side_effect=RuntimeError):
            for _ in range(MAX_CONCURRENT_CHECKS + 1):
                with self.assertRaises(RuntimeError):
                    validate_legacy_api_token("wrong")

    def test_slots_are_shared_between_threads(self):
        results = []
        barrier = threading.Barrier(MAX_CONCURRENT_CHECKS + 2)
        finished = threading.Barrier(MAX_CONCURRENT_CHECKS + 2)

        def use_slot():
            barrier.wait(timeout=10)
            try:
                with self.limiter.slot():
                    results.append("slot")
                    finished.wait(timeout=10)
            except Throttled:
                results.append("throttled")
                finished.wait(timeout=10)

        threads = [threading.Thread(target=use_slot) for _ in range(MAX_CONCURRENT_CHECKS + 2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(MAX_CONCURRENT_CHECKS, results.count("slot"))
        self.assertEqual(2, results.count("throttled"))


class TestLegacyAPITokenRequests(LegacyAPITokenTestCase):
    def _get(self, token: str, path: str = "/api/users/me/"):
        return APIClient().get(path, HTTP_AUTHORIZATION=f"APIToken {token}")

    def _assert_rejected(self, legacy_token: API_Token_Multiple, message: str) -> None:
        response = self._get(LEGACY_TOKEN)
        self.assertEqual(401, response.status_code)
        self.assertEqual(message, response.data["message"])

        legacy_token.refresh_from_db()
        self.assertEqual(get_api_token_digest(LEGACY_TOKEN), legacy_token.api_token_digest)

        with patch(f"{MODULE}.PasswordHasher.verify") as verify_mock:
            response = self._get(LEGACY_TOKEN)
            verify_mock.assert_not_called()

        self.assertEqual(401, response.status_code)
        self.assertEqual(message, response.data["message"])

    def test_legacy_token_is_verified_only_once(self):
        self._create_legacy_token()
        self.assertEqual(200, self._get(LEGACY_TOKEN).status_code)

        with patch(f"{MODULE}.PasswordHasher.verify") as verify_mock:
            response = self._get(LEGACY_TOKEN)
            verify_mock.assert_not_called()

        self.assertEqual(200, response.status_code)
        self.assertEqual("legacy_user", response.data["username"])

    def test_digest_is_stored_if_request_fails(self):
        legacy_token = self._create_legacy_token()

        # The transaction of the request is rolled back
        self.assertEqual(404, self._get(LEGACY_TOKEN, "/api/products/99999/").status_code)

        legacy_token.refresh_from_db()
        self.assertEqual(get_api_token_digest(LEGACY_TOKEN), legacy_token.api_token_digest)

        with patch(f"{MODULE}.PasswordHasher.verify") as verify_mock:
            self.assertEqual(404, self._get(LEGACY_TOKEN, "/api/products/99999/").status_code)
            verify_mock.assert_not_called()

    def test_digest_is_not_stored_for_wrong_token(self):
        legacy_token = self._create_legacy_token()

        self.assertEqual(401, self._get("wrong").status_code)

        legacy_token.refresh_from_db()
        self.assertIsNone(legacy_token.api_token_digest)

    def test_digest_cannot_be_stored(self):
        legacy_token = self._create_legacy_token()

        with patch(f"{MODULE}._store_digest", side_effect=DatabaseError("locked")):
            with self.assertLogs("secobserve.access_control", level="WARNING") as logs:
                self.assertEqual(200, self._get(LEGACY_TOKEN).status_code)

        self.assertIn("Digest of API token could not be stored", logs.output[0])
        legacy_token.refresh_from_db()
        self.assertIsNone(legacy_token.api_token_digest)

    def test_expired_token(self):
        legacy_token = self._create_legacy_token(expiration_date=date.today() - timedelta(days=1))
        self._assert_rejected(legacy_token, "API token has expired.")

    def test_token_expires_today(self):
        self._create_legacy_token(expiration_date=date.today())
        self.assertEqual(200, self._get(LEGACY_TOKEN).status_code)

    def test_deactivated_user(self):
        self.user.is_active = False
        self.user.save()
        self._assert_rejected(self._create_legacy_token(), "User is deactivated.")

    def test_expired_token_is_no_failure(self):
        self._create_legacy_token(expiration_date=date.today() - timedelta(days=1))
        for _ in range(MAX_FAILED_CHECKS + 1):
            self.assertEqual(401, self._get(LEGACY_TOKEN).status_code)
            API_Token_Multiple.objects.update(api_token_digest=None)

    def test_failure_limit(self):
        self._create_legacy_token()
        new_token = create_user_api_token(self.user, "new", None)

        for _ in range(MAX_FAILED_CHECKS):
            self.assertEqual(401, self._get("wrong").status_code)

        # The limit does not depend on the address of the client
        response = APIClient().get(
            "/api/users/me/", HTTP_AUTHORIZATION="APIToken wrong", HTTP_X_FORWARDED_FOR="10.1.2.3"
        )
        self.assertEqual(429, response.status_code)
        self.assertTrue(0 < int(response["Retry-After"]) <= FAILED_CHECKS_PERIOD)

        # Tokens with digest are not affected
        self.assertEqual(200, self._get(new_token).status_code)

    def test_new_token_without_password_hasher(self):
        self._create_legacy_token()
        new_token = create_user_api_token(self.user, "new", None)

        with patch(f"{MODULE}.PasswordHasher.verify") as verify_mock:
            api_token = APITokenAuthentication()._validate_api_token(new_token)
            verify_mock.assert_not_called()

        self.assertEqual("new", api_token.name)
