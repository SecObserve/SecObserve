from datetime import date
from unittest.mock import patch

from django.http import HttpRequest
from rest_framework.exceptions import AuthenticationFailed

from application.access_control.models import API_Token_Multiple, User
from application.access_control.services.api_token_authentication import (
    APITokenAuthentication,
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
