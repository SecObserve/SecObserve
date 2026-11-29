from datetime import date
from unittest.mock import patch

from argon2 import PasswordHasher
from rest_framework.exceptions import ValidationError

from application.access_control.models import API_Token_Multiple, User
from application.access_control.services.user_api_token import (
    create_user_api_token,
    get_api_token_digest,
    revoke_user_api_token,
)
from unittests.base_test_case import BaseTestCase


class TestUserApiToken(BaseTestCase):
    @patch("application.access_control.models.API_Token_Multiple.objects.get")
    def test_create_api_token_exists(self, mock):
        mock.return_value = API_Token_Multiple()

        with self.assertRaises(ValidationError):
            create_user_api_token(self.user_internal, "api_token_name", date.today())
            mock.assert_called_with(self.user_internal, name="api_token_name")

    @patch("application.access_control.models.API_Token_Multiple.objects.get")
    @patch("application.access_control.models.API_Token_Multiple.save")
    def test_create_api_token_new(self, save_mock, get_mock):
        get_mock.side_effect = API_Token_Multiple.DoesNotExist()

        api_token = create_user_api_token(self.user_internal, "api_token_name", date.today())

        self.assertEqual(42, len(api_token))
        get_mock.assert_called_with(user=self.user_internal, name="api_token_name")
        save_mock.assert_called()

    def test_create_api_token_digest(self):
        user = User.objects.create(username="token_user")

        api_token = create_user_api_token(user, "api_token_name", None)

        api_token_object = API_Token_Multiple.objects.get(user=user)
        self.assertEqual(get_api_token_digest(api_token), api_token_object.api_token_digest)
        # Previous versions still need the hash, e.g. during a rolling upgrade
        self.assertTrue(PasswordHasher().verify(api_token_object.api_token_hash, api_token))

    @patch("application.access_control.models.API_Token_Multiple.objects.get")
    @patch("application.access_control.models.API_Token_Multiple.delete")
    def test_revoke_api_token(self, delete_mock, get_mock):
        get_mock.return_value = API_Token_Multiple()

        revoke_user_api_token(self.user_internal, "api_token_name")

        get_mock.assert_called_with(user=self.user_internal, name="api_token_name")
        self.assertEqual(1, delete_mock.call_count)
