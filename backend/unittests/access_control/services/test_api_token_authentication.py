from datetime import date, timedelta
from unittest.mock import MagicMock, patch

from django.db import DatabaseError
from django.http import HttpRequest
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIClient

from application.access_control.models import API_Token_Multiple, User
from application.access_control.services.api_token_authentication import (
    LAST_USED_INTERVAL,
    APITokenAuthentication,
    _store_last_used,
)
from application.access_control.services.user_api_token import create_user_api_token
from unittests.base_test_case import BaseTestCase


class TestAPITokenAuthentication(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()

        self.api_token_object = API_Token_Multiple(user=self.user_internal, api_token_hash="hash")

    # --- authenticate_header ---

    def test_authenticate_header(self):
        api_token_authentication = APITokenAuthentication()
        self.assertEqual("APIToken", api_token_authentication.authenticate_header(None))

    # --- validate_api_token ---

    def test_validate_api_token_none(self):
        user = User.objects.create(username="token_user")
        create_user_api_token(user, "name", None)

        self.assertIsNone(APITokenAuthentication()._validate_api_token("sss"))

    def test_validate_api_token_found(self):
        user = User.objects.create(username="token_user")
        create_user_api_token(user, "other_name", None)
        api_token = create_user_api_token(user, "name", None)

        self.assertEqual(
            API_Token_Multiple.objects.get(user=user, name="name"),
            APITokenAuthentication()._validate_api_token(api_token),
        )

    def test_validate_api_token_hash_and_digest_are_no_tokens(self):
        user = User.objects.create(username="token_user")
        create_user_api_token(user, "name", None)
        api_token_object = API_Token_Multiple.objects.get(user=user)

        for value in (api_token_object.api_token_hash, api_token_object.api_token_digest):
            self.assertIsNone(APITokenAuthentication()._validate_api_token(value))

    # --- authenticate ---

    def test_authenticate_no_header(self):
        request = HttpRequest()
        api_token_authentication = APITokenAuthentication()
        user = api_token_authentication.authenticate(request)

        self.assertIsNone(user)

    def test_authenticate_invalid_header_1(self):
        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"header"
        with self.assertRaises(AuthenticationFailed) as e:
            api_token_authentication = APITokenAuthentication()
            api_token_authentication.authenticate(request)

        self.assertEqual("Invalid token header: No credentials provided.", str(e.exception))

    def test_authenticate_invalid_header_spaces(self):
        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"header token_1 token_2"
        with self.assertRaises(AuthenticationFailed) as e:
            api_token_authentication = APITokenAuthentication()
            api_token_authentication.authenticate(request)

        self.assertEqual(
            "Invalid token header: Token string should not contain spaces.",
            str(e.exception),
        )

    def test_authenticate_invalid_header_not_utf8(self):
        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"APIToken \xff"
        with self.assertRaises(AuthenticationFailed) as e:
            APITokenAuthentication().authenticate(request)

        self.assertEqual(
            "Invalid token header: Token string should not contain invalid characters.",
            str(e.exception),
        )

    def test_authenticate_wrong_header(self):
        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"header token"
        api_token_authentication = APITokenAuthentication()
        user = api_token_authentication.authenticate(request)

        self.assertIsNone(user)

    @patch("application.access_control.services.api_token_authentication.APITokenAuthentication._validate_api_token")
    def test_authenticate_wrong_token(self, mock):
        mock.return_value = None

        with self.assertRaises(AuthenticationFailed) as e:
            request = HttpRequest()
            request.META["HTTP_AUTHORIZATION"] = b"APIToken token"
            api_token_authentication = APITokenAuthentication()
            api_token_authentication.authenticate(request)

        self.assertEqual("Invalid API token.", str(e.exception))

    @patch("application.access_control.services.api_token_authentication.APITokenAuthentication._validate_api_token")
    def test_authenticate_user_deactivated(self, mock):
        self.user_internal.is_active = False
        mock.return_value = API_Token_Multiple(user=self.user_internal)

        with self.assertRaises(AuthenticationFailed) as e:
            request = HttpRequest()
            request.META["HTTP_AUTHORIZATION"] = b"APIToken token"
            api_token_authentication = APITokenAuthentication()
            api_token_authentication.authenticate(request)

        self.assertEqual("User is deactivated.", str(e.exception))

    @patch("application.access_control.services.api_token_authentication.APITokenAuthentication._validate_api_token")
    def test_authenticate_expired_token(self, mock):
        mock.return_value = API_Token_Multiple(user=self.user_internal, expiration_date=date(2020, 1, 1))

        with self.assertRaises(AuthenticationFailed) as e:
            request = HttpRequest()
            request.META["HTTP_AUTHORIZATION"] = b"APIToken token"
            api_token_authentication = APITokenAuthentication()
            api_token_authentication.authenticate(request)

        self.assertEqual("API token has expired.", str(e.exception))

    @patch("application.access_control.services.api_token_authentication.APITokenAuthentication._validate_api_token")
    def test_authenticate_successful(self, mock):
        mock.return_value = self.api_token_object

        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"APIToken token"
        api_token_authentication = APITokenAuthentication()
        user, _ = api_token_authentication.authenticate(request)

        self.assertEqual(self.user_internal, user)


class TestAPITokenLastUsed(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()

        self.user = User.objects.create(username="token_user", is_superuser=True)
        self.token = create_user_api_token(self.user, "name", None)
        self.api_token = API_Token_Multiple.objects.get(user=self.user)

    def _get(self, path: str = "/api/users/me/") -> int:
        status_code = APIClient().get(path, HTTP_AUTHORIZATION=f"APIToken {self.token}").status_code
        self.api_token.refresh_from_db()
        return status_code

    def test_created_and_not_used(self) -> None:
        self.assertAlmostEqual(timezone.now(), self.api_token.created, delta=timedelta(minutes=1))
        self.assertIsNone(self.api_token.last_used)

    def test_used(self) -> None:
        before = timezone.now()

        self.assertEqual(200, self._get())

        self.assertTrue(before <= self.api_token.last_used <= timezone.now())

    def test_used_if_request_fails(self) -> None:
        # The transaction of the request is rolled back
        self.assertEqual(404, self._get("/api/products/99999/"))

        self.assertIsNotNone(self.api_token.last_used)

    def test_not_used_if_rejected(self) -> None:
        API_Token_Multiple.objects.update(expiration_date=date.today() - timedelta(days=1))

        self.assertEqual(401, self._get())

        self.assertIsNone(self.api_token.last_used)

    def test_interval(self) -> None:
        recently = timezone.now() - LAST_USED_INTERVAL / 2
        API_Token_Multiple.objects.update(last_used=recently)
        self.assertEqual(200, self._get())
        self.assertEqual(recently, self.api_token.last_used)

        earlier = timezone.now() - LAST_USED_INTERVAL
        API_Token_Multiple.objects.update(last_used=earlier)
        self.assertEqual(200, self._get())
        self.assertGreater(self.api_token.last_used, earlier)

    def test_later_use_is_not_overwritten(self) -> None:
        # A long running import finishes after a request that started later
        later = timezone.now()
        API_Token_Multiple.objects.update(last_used=later)

        _store_last_used(self.api_token.pk, later - timedelta(minutes=30))

        self.api_token.refresh_from_db()
        self.assertEqual(later, self.api_token.last_used)

    def test_interval_of_parallel_requests(self) -> None:
        # Both requests have been authenticated before one of them stored its use
        first = timezone.now()
        _store_last_used(self.api_token.pk, first)
        _store_last_used(self.api_token.pk, first + LAST_USED_INTERVAL / 2)

        self.api_token.refresh_from_db()
        self.assertEqual(first, self.api_token.last_used)

    @patch("application.access_control.services.api_token_authentication._store_last_used")
    def test_cannot_be_stored(self, mock_store_last_used: MagicMock) -> None:
        mock_store_last_used.side_effect = DatabaseError("locked")

        with self.assertLogs("secobserve.access_control", level="WARNING") as logs:
            self.assertEqual(200, self._get())

        self.assertIn("Last use of API token could not be stored", logs.output[0])
        self.assertIsNone(self.api_token.last_used)
