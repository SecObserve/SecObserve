import os
import time
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError
from django.http import HttpRequest
from rest_framework.exceptions import AuthenticationFailed

from application.access_control.models import Authorization_Group_Member, User
from application.access_control.services.oidc_authentication import (
    OIDCAuthentication,
    _get_jwks_client,
)
from application.access_control.services.oidc_login_allowed_groups import (
    OIDCLoginNotAllowed,
)
from application.commons.models import Settings
from unittests.base_test_case import BaseTestCase


class TestOIDCAuthentication(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        # Tests patch PyJWKClient.__init__, so a cached client must not outlive the test that created it
        self.addCleanup(_get_jwks_client.cache_clear)

    # --- authenticate ---

    def test_authenticate_no_header(self):
        request = HttpRequest()
        oidc_authentication = OIDCAuthentication()
        user = oidc_authentication.authenticate(request)

        self.assertIsNone(user)

    def test_authenticate_invalid_header_1(self):
        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"header"
        with self.assertRaises(AuthenticationFailed) as e:
            oidc_authentication = OIDCAuthentication()
            oidc_authentication.authenticate(request)

        self.assertEqual("Invalid token header: No credentials provided.", str(e.exception))

    def test_authenticate_invalid_header_spaces(self):
        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"header token_1 token_2"
        with self.assertRaises(AuthenticationFailed) as e:
            oidc_authentication = OIDCAuthentication()
            oidc_authentication.authenticate(request)

        self.assertEqual(
            "Invalid token header: Token string should not contain spaces.",
            str(e.exception),
        )

    def test_authenticate_invalid_header_not_utf8(self):
        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"Bearer \xff"
        with self.assertRaises(AuthenticationFailed) as e:
            OIDCAuthentication().authenticate(request)

        self.assertEqual(
            "Invalid token header: Token string should not contain invalid characters.",
            str(e.exception),
        )

    def test_authenticate_wrong_header(self):
        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"header token"
        oidc_authentication = OIDCAuthentication()
        user = oidc_authentication.authenticate(request)

        self.assertIsNone(user)

    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._validate_jwt")
    def test_authenticate_wrong_token(self, mock):
        mock.return_value = None

        with self.assertRaises(AuthenticationFailed) as e:
            request = HttpRequest()
            request.META["HTTP_AUTHORIZATION"] = b"Bearer token"
            oidc_authentication = OIDCAuthentication()
            oidc_authentication.authenticate(request)

        self.assertEqual("Invalid token.", str(e.exception))

    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._validate_jwt")
    def test_authenticate_user_deactivated(self, mock):
        mock.return_value = (self.user_internal, {"preferred_username": self.user_internal.username})
        self.user_internal.is_active = False

        with self.assertRaises(AuthenticationFailed) as e:
            request = HttpRequest()
            request.META["HTTP_AUTHORIZATION"] = b"Bearer token"
            oidc_authentication = OIDCAuthentication()
            oidc_authentication.authenticate(request)

        self.assertEqual("User is deactivated.", str(e.exception))

        self.user_internal.is_active = True

    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._validate_jwt")
    def test_authenticate_successful(self, mock):
        expected_payload = {"preferred_username": self.user_internal.username, "auth_time": 1234567890}
        mock.return_value = (self.user_internal, expected_payload)

        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"Bearer token"
        oidc_authentication = OIDCAuthentication()
        user, payload = oidc_authentication.authenticate(request)

        self.assertEqual(self.user_internal, user)
        self.assertEqual(expected_payload, payload)

    @patch.dict(
        "os.environ",
        {
            "OIDC_GROUPS": "groups",
            "OIDC_LOGIN_ALLOWED_GROUPS": "other_group",
        },
    )
    @patch("application.access_control.services.oidc_authentication.decode")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    @patch("application.access_control.services.oidc_authentication.get_user_by_username")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._create_user")
    def test_authenticate_denies_nonmember_first_login_no_user_created(
        self,
        create_user_mock,
        get_user_mock,
        get_signing_key_mock,
        pyjwkclient_mock,
        openid_configuration_mock,
        jwt_mock,
    ):
        user_count = User.objects.count()

        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        get_signing_key_mock.return_value = MockPyJWK("test_key")
        jwt_mock.return_value = {"preferred_username": "test_username", "groups": ["test_group_1"]}
        get_user_mock.return_value = None

        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"Bearer token"

        with self.assertRaises(OIDCLoginNotAllowed) as e:
            OIDCAuthentication().authenticate(request)

        self.assertEqual("You are not allowed to log in to this instance", str(e.exception))
        self.assertEqual(user_count, User.objects.count())
        get_user_mock.assert_not_called()
        create_user_mock.assert_not_called()

    @patch.dict(
        "os.environ",
        {
            "OIDC_GROUPS": "groups",
            "OIDC_LOGIN_ALLOWED_GROUPS": "other_group",
        },
    )
    @patch("application.access_control.services.oidc_authentication.decode")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._check_user_change")
    def test_authenticate_denies_existing_user_keeps_is_active(
        self,
        check_user_change_mock,
        get_signing_key_mock,
        pyjwkclient_mock,
        openid_configuration_mock,
        jwt_mock,
    ):
        existing_user = User.objects.create_user(username="test_username", is_active=True)

        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        get_signing_key_mock.return_value = MockPyJWK("test_key")
        jwt_mock.return_value = {"preferred_username": "test_username", "groups": ["test_group_1"]}

        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"Bearer token"

        with self.assertRaises(OIDCLoginNotAllowed) as e:
            OIDCAuthentication().authenticate(request)

        self.assertEqual("You are not allowed to log in to this instance", str(e.exception))
        check_user_change_mock.assert_not_called()

        existing_user.refresh_from_db()
        self.assertTrue(existing_user.is_active)
        self.assertFalse(existing_user.is_oidc_user)

    @patch.dict(
        "os.environ",
        {
            "OIDC_GROUPS": "groups",
            "OIDC_LOGIN_ALLOWED_GROUPS": "allowed_group",
        },
    )
    @patch("application.access_control.services.oidc_authentication.decode")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    @patch("application.access_control.services.oidc_authentication.get_user_by_username")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_authenticate_allows_member_first_login(
        self,
        synchronize_groups_mock,
        get_user_mock,
        get_signing_key_mock,
        pyjwkclient_mock,
        openid_configuration_mock,
        jwt_mock,
    ):
        User.objects.filter(username="test_username").delete()
        payload = {
            "preferred_username": "test_username",
            "given_name": "test_first_name",
            "family_name": "test_last_name",
            "name": "test_full_name",
            "email": "test_email",
            "groups": ["allowed_group"],
        }
        get_user_mock.return_value = None

        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        get_signing_key_mock.return_value = MockPyJWK("test_key")
        jwt_mock.return_value = payload

        request = HttpRequest()
        request.META["HTTP_AUTHORIZATION"] = b"Bearer token"
        user, returned_payload = OIDCAuthentication().authenticate(request)

        self.assertEqual("test_username", user.username)
        self.assertEqual("test_first_name", user.first_name)
        self.assertEqual("test_last_name", user.last_name)
        self.assertEqual("test_first_name test_last_name", user.full_name)
        self.assertEqual("test_email", user.email)
        self.assertEqual("0ed954ebe3ae6a9156654ac4e213ae1d0d07cbcde33f51a0f1100d3d66d34a49", user.oidc_groups_hash)
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_oidc_user)
        self.assertEqual(payload, returned_payload)

        user = User.objects.get(username="test_username")
        self.assertEqual("test_username", user.username)
        synchronize_groups_mock.assert_called_with(user, payload)

    # --- authenticate_header ---

    def test_authenticate_header(self):
        oidc_authentication = OIDCAuthentication()
        self.assertEqual("Bearer", oidc_authentication.authenticate_header(None))

    # --- _validate_jwt ---

    @patch("application.access_control.services.oidc_authentication.decode")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    def test_validate_jwt_message(self, get_signing_key_mock, pyjwkclient_mock, openid_configuration_mock, jwt_mock):
        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        mock_py_jwk = MockPyJWK("test_key")
        get_signing_key_mock.return_value = mock_py_jwk
        jwt_mock.side_effect = jwt.ExpiredSignatureError("Signature expired")

        settings = Settings.load()
        settings.oidc_clock_skew = 9
        settings.oidc_strict_audience = True
        settings.save()

        with self.assertRaises(AuthenticationFailed) as e:
            oidc_authentication = OIDCAuthentication()
            oidc_authentication._validate_jwt("token")

        self.assertEqual("Signature expired", str(e.exception))
        openid_configuration_mock.assert_called_once()
        pyjwkclient_mock.assert_called_once_with("test_jwks_uri")
        get_signing_key_mock.assert_called_once_with("token")
        jwt_mock.assert_called_with(
            jwt="token",
            options={
                "verify_signature": True,
                "verify_aud": True,
                "strict_aud": True,
                "require": ["exp", "iss"],
                "verify_iat": True,
                "verify_exp": True,
                "verify_nbf": True,
            },
            key="test_key",
            algorithms=["RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA"],
            audience="client_id",
            issuer="https://authority",
            leeway=9,
        )

    @patch("application.access_control.services.oidc_authentication.decode")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    def test_validate_jwt_strict_audience_disabled(
        self, get_signing_key_mock, pyjwkclient_mock, openid_configuration_mock, jwt_mock
    ):
        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        mock_py_jwk = MockPyJWK("test_key")
        get_signing_key_mock.return_value = mock_py_jwk
        jwt_mock.side_effect = jwt.ExpiredSignatureError("Signature expired")

        settings = Settings.load()
        settings.oidc_clock_skew = 0
        settings.oidc_strict_audience = False
        settings.save()

        with self.assertRaises(AuthenticationFailed):
            oidc_authentication = OIDCAuthentication()
            oidc_authentication._validate_jwt("token")

        jwt_mock.assert_called_with(
            jwt="token",
            options={
                "verify_signature": True,
                "verify_aud": True,
                "strict_aud": False,
                "require": ["exp", "iss"],
                "verify_iat": True,
                "verify_exp": True,
                "verify_nbf": True,
            },
            key="test_key",
            algorithms=["RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA"],
            audience="client_id",
            issuer="https://authority",
            leeway=0,
        )

    @patch("application.access_control.services.oidc_authentication.decode")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    @patch("application.access_control.services.oidc_authentication.get_user_by_username")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._create_user")
    def test_validate_jwt_user_not_found(
        self,
        create_user_mock,
        get_user_mock,
        get_signing_key_mock,
        pyjwkclient_mock,
        openid_configuration_mock,
        jwt_mock,
    ):
        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        mock_py_jwk = MockPyJWK("test_key")
        get_signing_key_mock.return_value = mock_py_jwk
        jwt_mock.return_value = {"preferred_username": "test_username"}
        get_user_mock.return_value = None
        expected_user = User(username="test_username")
        create_user_mock.return_value = expected_user

        settings = Settings.load()
        settings.oidc_clock_skew = 7
        settings.oidc_strict_audience = True
        settings.save()

        oidc_authentication = OIDCAuthentication()
        user, payload = oidc_authentication._validate_jwt("token")

        self.assertEqual(user, expected_user)
        self.assertEqual({"preferred_username": "test_username"}, payload)
        get_user_mock.assert_called_with("test_username")
        openid_configuration_mock.assert_called_once()
        pyjwkclient_mock.assert_called_once_with("test_jwks_uri")
        get_signing_key_mock.assert_called_once_with("token")
        jwt_mock.assert_called_with(
            jwt="token",
            options={
                "verify_signature": True,
                "verify_aud": True,
                "strict_aud": True,
                "require": ["exp", "iss"],
                "verify_iat": True,
                "verify_exp": True,
                "verify_nbf": True,
            },
            key="test_key",
            algorithms=["RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA"],
            audience="client_id",
            issuer="https://authority",
            leeway=7,
        )
        create_user_mock.assert_called_once_with("test_username", {"preferred_username": "test_username"})

    @patch("application.access_control.services.oidc_authentication.decode")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    @patch("application.access_control.services.oidc_authentication.get_user_by_username")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._check_user_change")
    def test_validate_jwt_service_account(
        self,
        check_user_change_mock,
        get_user_mock,
        get_signing_key_mock,
        pyjwkclient_mock,
        openid_configuration_mock,
        jwt_mock,
    ):
        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        get_signing_key_mock.return_value = MockPyJWK("test_key")
        jwt_mock.return_value = {"preferred_username": "sa"}
        get_user_mock.return_value = User(username="sa", is_service_account=True)

        with self.assertRaises(AuthenticationFailed) as e:
            OIDCAuthentication()._validate_jwt("token")

        self.assertEqual("Service accounts cannot sign in with OpenID Connect", str(e.exception.detail))
        check_user_change_mock.assert_not_called()

    @patch("application.access_control.services.oidc_authentication.decode")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    @patch("application.access_control.services.oidc_authentication.get_user_by_username")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._check_user_change")
    def test_validate_jwt_user_found(
        self,
        check_user_change_mock,
        get_user_mock,
        get_signing_key_mock,
        pyjwkclient_mock,
        openid_configuration_mock,
        jwt_mock,
    ):
        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        mock_py_jwk = MockPyJWK("test_key")
        get_signing_key_mock.return_value = mock_py_jwk
        jwt_mock.return_value = {"preferred_username": self.user_internal.username}
        get_user_mock.return_value = self.user_internal
        check_user_change_mock.return_value = self.user_internal

        settings = Settings.load()
        settings.oidc_clock_skew = 5
        settings.oidc_strict_audience = True
        settings.save()

        oidc_authentication = OIDCAuthentication()
        user, payload = oidc_authentication._validate_jwt("token")

        self.assertEqual(self.user_internal, user)
        self.assertEqual({"preferred_username": self.user_internal.username}, payload)
        get_user_mock.assert_called_with(self.user_internal.username)
        openid_configuration_mock.assert_called_once()
        pyjwkclient_mock.assert_called_once_with("test_jwks_uri")
        get_signing_key_mock.assert_called_once_with("token")
        jwt_mock.assert_called_with(
            jwt="token",
            options={
                "verify_signature": True,
                "verify_aud": True,
                "strict_aud": True,
                "require": ["exp", "iss"],
                "verify_iat": True,
                "verify_exp": True,
                "verify_nbf": True,
            },
            key="test_key",
            algorithms=["RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA"],
            audience="client_id",
            issuer="https://authority",
            leeway=5,
        )
        check_user_change_mock.assert_called_once_with(
            self.user_internal, {"preferred_username": self.user_internal.username}
        )

    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    @patch("application.access_control.services.oidc_authentication.get_user_by_username")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._check_user_change")
    def test_validate_jwt_es256(
        self,
        check_user_change_mock,
        get_user_mock,
        get_signing_key_mock,
        pyjwkclient_mock,
        openid_configuration_mock,
    ):
        private_key = ec.generate_private_key(ec.SECP256R1())
        token = jwt.encode(
            {
                "preferred_username": self.user_internal.username,
                "aud": "client_id",
                "iss": "https://authority",
                "exp": int(time.time()) + 300,
            },
            private_key,
            algorithm="ES256",
        )
        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        get_signing_key_mock.return_value = MockPyJWK(private_key.public_key())
        get_user_mock.return_value = self.user_internal
        check_user_change_mock.return_value = self.user_internal

        oidc_authentication = OIDCAuthentication()
        user, payload = oidc_authentication._validate_jwt(token)

        self.assertEqual(self.user_internal, user)
        self.assertEqual(self.user_internal.username, payload["preferred_username"])

    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    def test_validate_jwt_key_type_mismatch(self, get_signing_key_mock, pyjwkclient_mock, openid_configuration_mock):
        token = self._create_es256_token(ec.generate_private_key(ec.SECP256R1()), "https://authority")
        rsa_public_key = rsa.generate_private_key(public_exponent=65537, key_size=2048).public_key()
        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        get_signing_key_mock.return_value = MockPyJWK(rsa_public_key)

        with self.assertRaises(AuthenticationFailed):
            OIDCAuthentication()._validate_jwt(token)

    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    def test_validate_jwt_foreign_issuer(self, get_signing_key_mock, pyjwkclient_mock, openid_configuration_mock):
        private_key = ec.generate_private_key(ec.SECP256R1())
        token = self._create_es256_token(private_key, "https://other-authority")
        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        get_signing_key_mock.return_value = MockPyJWK(private_key.public_key())

        with self.assertRaises(AuthenticationFailed) as e:
            oidc_authentication = OIDCAuthentication()
            oidc_authentication._validate_jwt(token)

        self.assertEqual("Invalid issuer", str(e.exception))

    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    def test_validate_jwt_no_issuer(self, get_signing_key_mock, pyjwkclient_mock, openid_configuration_mock):
        private_key = ec.generate_private_key(ec.SECP256R1())
        token = self._create_es256_token(private_key, None)
        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        get_signing_key_mock.return_value = MockPyJWK(private_key.public_key())

        with self.assertRaises(AuthenticationFailed) as e:
            oidc_authentication = OIDCAuthentication()
            oidc_authentication._validate_jwt(token)

        self.assertEqual('Token is missing the "iss" claim', str(e.exception))

    @patch.dict(os.environ, {"OIDC_ISSUER": "https://issuer"})
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.__init__")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.get_signing_key_from_jwt")
    @patch("application.access_control.services.oidc_authentication.get_user_by_username")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._check_user_change")
    def test_validate_jwt_configured_issuer(
        self,
        check_user_change_mock,
        get_user_mock,
        get_signing_key_mock,
        pyjwkclient_mock,
        openid_configuration_mock,
    ):
        private_key = ec.generate_private_key(ec.SECP256R1())
        openid_configuration_mock.return_value = ("test_jwks_uri", "https://authority")
        pyjwkclient_mock.return_value = None
        get_signing_key_mock.return_value = MockPyJWK(private_key.public_key())
        get_user_mock.return_value = self.user_internal
        check_user_change_mock.return_value = self.user_internal

        oidc_authentication = OIDCAuthentication()
        user, payload = oidc_authentication._validate_jwt(self._create_es256_token(private_key, "https://issuer"))

        self.assertEqual(self.user_internal, user)
        self.assertEqual("https://issuer", payload["iss"])

        with self.assertRaises(AuthenticationFailed) as e:
            oidc_authentication._validate_jwt(self._create_es256_token(private_key, "https://authority"))

        self.assertEqual("Invalid issuer", str(e.exception))

    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._get_openid_configuration")
    @patch("application.access_control.services.oidc_authentication.PyJWKClient.fetch_data")
    @patch("application.access_control.services.oidc_authentication.get_user_by_username")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._check_user_change")
    def test_validate_jwt_fetches_keys_once(
        self, check_user_change_mock, get_user_mock, fetch_data_mock, openid_configuration_mock
    ):
        get_user_mock.return_value = self.user_internal
        check_user_change_mock.return_value = self.user_internal
        private_key = ec.generate_private_key(ec.SECP256R1())
        public_jwk = jwt.algorithms.ECAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
        public_jwk["kid"] = "key_1"
        fetch_data_mock.return_value = {"keys": [public_jwk]}
        openid_configuration_mock.return_value = ("https://authority/jwks", "https://authority")
        token = jwt.encode(
            {
                "preferred_username": self.user_internal.username,
                "aud": "client_id",
                "iss": "https://authority",
                "exp": int(time.time()) + 300,
            },
            private_key,
            algorithm="ES256",
            headers={"kid": "key_1"},
        )

        for _ in range(2):
            user, _payload = OIDCAuthentication()._validate_jwt(token)
            self.assertEqual(self.user_internal, user)

        fetch_data_mock.assert_called_once()

    def _create_es256_token(self, private_key: ec.EllipticCurvePrivateKey, issuer: str | None) -> str:
        claims = {
            "preferred_username": self.user_internal.username,
            "aud": "client_id",
            "exp": int(time.time()) + 300,
        }
        if issuer:
            claims["iss"] = issuer
        return jwt.encode(claims, private_key, algorithm="ES256")

    @patch("requests.request")
    def test_get_openid_configuration(self, requests_mock):
        cache.delete("oidc_configuration")
        requests_mock.return_value = MockResponse()
        oidc_authentication = OIDCAuthentication()
        jwks_uri, issuer = oidc_authentication._get_openid_configuration()

        self.assertEqual("https://authority/.well-known/jwks.json", jwks_uri)
        self.assertEqual("https://authority", issuer)
        requests_mock.assert_called_once_with(
            method="GET",
            url="https://authority/.well-known/openid-configuration",
            timeout=60,
        )
        cache.delete("oidc_configuration")

    @patch("requests.request")
    def test_get_openid_configuration_no_jwks_uri(self, requests_mock):
        cache.delete("oidc_configuration")
        requests_mock.return_value = MockResponse({"issuer": "https://authority"})
        oidc_authentication = OIDCAuthentication()

        with self.assertRaises(AuthenticationFailed) as e:
            oidc_authentication._get_openid_configuration()

        self.assertEqual("No jwks_uri found in OpenID configuration", str(e.exception))

    @patch("requests.request")
    def test_get_openid_configuration_no_issuer(self, requests_mock):
        cache.delete("oidc_configuration")
        requests_mock.return_value = MockResponse({"jwks_uri": "https://authority/.well-known/jwks.json"})
        oidc_authentication = OIDCAuthentication()
        jwks_uri, issuer = oidc_authentication._get_openid_configuration()

        self.assertEqual("https://authority/.well-known/jwks.json", jwks_uri)
        self.assertEqual("", issuer)
        cache.delete("oidc_configuration")

    # --- _get_issuer ---

    def test_get_issuer_discovered(self):
        oidc_authentication = OIDCAuthentication()
        self.assertEqual("https://authority", oidc_authentication._get_issuer("https://authority"))

    @patch.dict(os.environ, {"OIDC_ISSUER": "https://issuer"})
    def test_get_issuer_from_environment(self):
        oidc_authentication = OIDCAuthentication()
        self.assertEqual("https://issuer", oidc_authentication._get_issuer("https://authority"))

    def test_get_issuer_missing(self):
        oidc_authentication = OIDCAuthentication()

        with self.assertRaises(AuthenticationFailed) as e:
            oidc_authentication._get_issuer("")

        self.assertEqual(
            "No issuer found in OpenID configuration and OIDC_ISSUER is not set",
            str(e.exception),
        )

    @patch("application.access_control.services.oidc_authentication.User.save")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_create_user(self, synchronize_groups_mock, user_save_mock):
        oidc_authentication = OIDCAuthentication()
        payload = {
            "preferred_username": "test_username",
            "given_name": "test_first_name",
            "family_name": "test_last_name",
            "name": "test_full_name",
            "email": "test_email",
            "groups": ["test_group_1", "test_group_2"],
        }

        user = oidc_authentication._create_user("test_username", payload)

        self.assertEqual("test_username", user.username)
        self.assertEqual("test_first_name", user.first_name)
        self.assertEqual("test_last_name", user.last_name)
        self.assertEqual("test_full_name", user.full_name)
        self.assertEqual("test_email", user.email)
        self.assertEqual(
            "4f7bbd75dd70222a2f4e9bbd6c8a7da590afda806083f44b1a75cda714d64dde",
            user.oidc_groups_hash,
        )
        self.assertFalse(user.is_external)

        user_save_mock.assert_called_once()
        synchronize_groups_mock.assert_called_with(user, payload)

    @patch("application.access_control.services.oidc_authentication.User.save")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_create_user_internal(self, synchronize_groups_mock, user_save_mock):
        settings = Settings.load()
        settings.internal_users = ".*@example.com, .*@test.com"
        settings.save()

        oidc_authentication = OIDCAuthentication()
        payload = {
            "preferred_username": "test_username",
            "given_name": "test_first_name",
            "family_name": "test_last_name",
            "name": "test_full_name",
            "email": "test_email@test.com",
            "groups": ["test_group_1", "test_group_2"],
        }

        user = oidc_authentication._create_user("test_username", payload)

        self.assertEqual("test_username", user.username)
        self.assertEqual("test_first_name", user.first_name)
        self.assertEqual("test_last_name", user.last_name)
        self.assertEqual("test_full_name", user.full_name)
        self.assertEqual("test_email@test.com", user.email)
        self.assertEqual(
            "4f7bbd75dd70222a2f4e9bbd6c8a7da590afda806083f44b1a75cda714d64dde",
            user.oidc_groups_hash,
        )
        self.assertFalse(user.is_external)

        user_save_mock.assert_called_once()
        synchronize_groups_mock.assert_called_with(user, payload)

        settings.internal_users = ""
        settings.save()

    @patch("application.access_control.services.oidc_authentication.User.save")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_create_user_external(self, synchronize_groups_mock, user_save_mock):
        settings = Settings.load()
        settings.internal_users = ".*@example.com, .*@test.com"
        settings.save()

        oidc_authentication = OIDCAuthentication()
        payload = {
            "preferred_username": "test_username",
            "given_name": "test_first_name",
            "family_name": "test_last_name",
            "name": "test_full_name",
            "email": "test_email@test.net",
            "groups": ["test_group_1", "test_group_2"],
        }

        user = oidc_authentication._create_user("test_username", payload)

        self.assertEqual("test_username", user.username)
        self.assertEqual("test_first_name", user.first_name)
        self.assertEqual("test_last_name", user.last_name)
        self.assertEqual("test_full_name", user.full_name)
        self.assertEqual("test_email@test.net", user.email)
        self.assertEqual(
            "4f7bbd75dd70222a2f4e9bbd6c8a7da590afda806083f44b1a75cda714d64dde",
            user.oidc_groups_hash,
        )
        self.assertTrue(user.is_external)

        user_save_mock.assert_called_once()
        synchronize_groups_mock.assert_called_with(user, payload)

        settings.internal_users = ""
        settings.save()

    @patch("application.access_control.services.oidc_authentication.User.save")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_create_user_no_claim_mappings(self, synchronize_groups_mock, user_save_mock):
        oidc_authentication = OIDCAuthentication()
        payload = {
            "preferred_username": "test_username",
            "given_name": "test_first_name",
            "family_name": "test_last_name",
            "name": "test_full_name",
            "email": "test_email",
            "groups": ["test_group_1", "test_group_2"],
        }

        with patch.dict(
            "os.environ",
            {
                "OIDC_FIRST_NAME": "",
                "OIDC_LAST_NAME": "",
                "OIDC_FULL_NAME": "",
                "OIDC_EMAIL": "",
                "OIDC_GROUPS": "",
            },
        ):
            user = oidc_authentication._create_user("test_username", payload)

            self.assertEqual("test_username", user.username)
            self.assertEqual("", user.first_name)
            self.assertEqual("", user.last_name)
            self.assertEqual("", user.full_name)
            self.assertEqual("", user.email)
            self.assertEqual("", user.oidc_groups_hash)
            user_save_mock.assert_called_once()
            synchronize_groups_mock.assert_called_with(user, payload)

    def test_create_user_race_with_service_account(self):
        User.objects.create_user(username="test_username", is_service_account=True)

        payload = {
            "preferred_username": "test_username",
            "email": "e",
            "given_name": "f",
            "family_name": "l",
            "name": "n",
        }
        with (
            patch("application.access_control.services.oidc_authentication.User.save", side_effect=IntegrityError),
            self.assertRaises(AuthenticationFailed) as e,
        ):
            OIDCAuthentication()._create_user("test_username", payload)

        self.assertEqual("Service accounts cannot sign in with OpenID Connect", str(e.exception))

    @patch("application.access_control.services.oidc_authentication.User.save")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_check_user_change_no_change(self, synchronize_groups_mock, user_save_mock):
        old_user = User(
            username="test_username",
            first_name="test_first_name",
            last_name="test_last_name",
            full_name="test_full_name",
            email="test_email",
            oidc_groups_hash="",
            is_oidc_user=True,
        )
        old_user.set_unusable_password()
        oidc_authentication = OIDCAuthentication()
        new_user = oidc_authentication._check_user_change(
            old_user,
            {
                "preferred_username": "test_username",
                "given_name": "test_first_name",
                "family_name": "test_last_name",
                "name": "test_full_name",
                "email": "test_email",
                "groups": [],
            },
        )

        self.assertEqual("test_username", new_user.username)
        self.assertEqual("test_first_name", new_user.first_name)
        self.assertEqual("test_last_name", new_user.last_name)
        self.assertEqual("test_full_name", new_user.full_name)
        self.assertEqual("test_email", new_user.email)
        user_save_mock.assert_not_called()
        synchronize_groups_mock.assert_not_called()

    @patch("application.access_control.services.oidc_authentication.User.save")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_check_user_change_no_claim_mappings(self, synchronize_groups_mock, user_save_mock):
        old_user = User(
            username="test_username",
            first_name="test_first_name",
            last_name="test_last_name",
            full_name="test_full_name",
            email="test_email",
            oidc_groups_hash="",
            is_oidc_user=True,
        )
        old_user.set_unusable_password()
        oidc_authentication = OIDCAuthentication()

        with patch.dict(
            "os.environ",
            {
                "OIDC_FIRST_NAME": "",
                "OIDC_LAST_NAME": "",
                "OIDC_FULL_NAME": "",
                "OIDC_EMAIL": "",
                "OIDC_GROUPS": "",
            },
        ):
            new_user = oidc_authentication._check_user_change(
                old_user,
                {
                    "preferred_username": "username",
                    "given_name": "first_name",
                    "family_name": "last_name",
                    "name": "full_name",
                    "email": "email",
                    "groups": ["group_1", "group_2"],
                },
            )

            self.assertEqual("test_username", new_user.username)
            self.assertEqual("test_first_name", new_user.first_name)
            self.assertEqual("test_last_name", new_user.last_name)
            self.assertEqual("test_full_name", new_user.full_name)
            self.assertEqual("test_email", new_user.email)
            self.assertEqual("", new_user.oidc_groups_hash)
            user_save_mock.assert_not_called()
            synchronize_groups_mock.assert_not_called()

    @patch("application.access_control.services.oidc_authentication.User.save")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_check_user_change_with_changes(self, synchronize_groups_mock, user_save_mock):
        old_user = User(
            username="test_username",
            first_name="test_first_name",
            last_name="test_last_name",
            full_name="test_full_name",
            email="test_email",
            oidc_groups_hash="",
        )
        oidc_authentication = OIDCAuthentication()
        payload = {
            "preferred_username": "test_username",
            "given_name": "test_first_name_new",
            "family_name": "test_last_name_new",
            "name": "test_full_name_new",
            "email": "test_email_new",
            "groups": ["test_group_1", "test_group_2"],
        }
        new_user = oidc_authentication._check_user_change(old_user, payload)

        self.assertEqual("test_username", new_user.username)
        self.assertEqual("test_first_name_new", new_user.first_name)
        self.assertEqual("test_last_name_new", new_user.last_name)
        self.assertEqual("test_full_name_new", new_user.full_name)
        self.assertEqual("test_email_new", new_user.email)
        self.assertEqual(
            "4f7bbd75dd70222a2f4e9bbd6c8a7da590afda806083f44b1a75cda714d64dde",
            new_user.oidc_groups_hash,
        )
        self.assertFalse(new_user.has_usable_password())
        user_save_mock.assert_called_once()
        synchronize_groups_mock.assert_called_with(new_user, payload)

    def test_get_groups_hash_group_boundaries(self):
        oidc_authentication = OIDCAuthentication()

        self.assertNotEqual(
            oidc_authentication._get_groups_hash({"groups": ["ab", "c"]}),
            oidc_authentication._get_groups_hash({"groups": ["a", "bc"]}),
        )

    def test_synchronize_groups(self):
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)

        oidc_authentication = OIDCAuthentication()
        user = User.objects.get(username="db_internal_write")
        payload = {"groups": ["oidc_1"]}

        oidc_authentication._synchronize_groups(user, payload)

        groups = user.authorization_groups.all().order_by("name")
        self.assertEqual(2, len(groups))
        self.assertEqual("non_oidc_group", groups[0].name)
        self.assertEqual("oidc_group_1", groups[1].name)

        payload = {"groups": ["oidc_2"]}

        oidc_authentication._synchronize_groups(user, payload)

        groups = user.authorization_groups.all().order_by("name")
        self.assertEqual(2, len(groups))
        self.assertEqual("non_oidc_group", groups[0].name)
        self.assertEqual("oidc_group_2", groups[1].name)

    def test_synchronize_groups_keeps_manager(self):
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)

        oidc_authentication = OIDCAuthentication()
        user = User.objects.get(username="db_internal_write")
        oidc_authentication._synchronize_groups(user, {"groups": ["oidc_1"]})
        Authorization_Group_Member.objects.filter(user=user, authorization_group__name="oidc_group_1").update(
            is_manager=True
        )

        oidc_authentication._synchronize_groups(user, {"groups": ["oidc_1", "oidc_2"]})

        members = Authorization_Group_Member.objects.filter(
            user=user, authorization_group__name__startswith="oidc_group"
        ).order_by("authorization_group__name")
        self.assertEqual(
            [("oidc_group_1", True), ("oidc_group_2", False)],
            [(member.authorization_group.name, member.is_manager) for member in members],
        )


class MockPyJWK:
    def __init__(self, key):
        self.key = key


class MockResponse:
    def __init__(self, json=None):
        self.raise_for_status_called = False
        self._json = (
            json
            if json is not None
            else {"jwks_uri": "https://authority/.well-known/jwks.json", "issuer": "https://authority"}
        )

    def raise_for_status(self):
        self.raise_for_status_called = True

    def json(self):
        if not self.raise_for_status_called:
            raise Exception("raise_for_status not called")
        return self._json


class TestOIDCInvitationConsumption(BaseTestCase):
    """Invitations matching the email of a first-time OIDC user are consumed on provisioning."""

    @patch("application.access_control.services.oidc_authentication.product_invitation_accept")
    @patch("application.access_control.services.oidc_authentication.User.save")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_create_user_consumes_invitations(self, synchronize_groups_mock, user_save_mock, invitation_accept_mock):
        oidc_authentication = OIDCAuthentication()
        payload = {
            "preferred_username": "invited_user",
            "given_name": "test_first_name",
            "family_name": "test_last_name",
            "name": "test_full_name",
            "email": "invited_user@example.com",
            "groups": ["test_group_1"],
        }

        user = oidc_authentication._create_user("invited_user", payload)

        self.assertEqual("invited_user", user.username)
        invitation_accept_mock.assert_called_once_with(user)
        synchronize_groups_mock.assert_called_with(user, payload)

    @patch("application.access_control.services.oidc_authentication.product_invitation_accept")
    @patch("application.access_control.services.oidc_authentication.User.save")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_create_user_unverified_email_keeps_invitations(
        self, synchronize_groups_mock, user_save_mock, invitation_accept_mock
    ):
        oidc_authentication = OIDCAuthentication()
        payload = {
            "preferred_username": "unverified_user",
            "given_name": "test_first_name",
            "family_name": "test_last_name",
            "name": "test_full_name",
            "email": "invited_user@example.com",
            "email_verified": False,
            "groups": ["test_group_1"],
        }

        oidc_authentication._create_user("unverified_user", payload)

        invitation_accept_mock.assert_not_called()

    @patch("application.access_control.services.oidc_authentication.product_invitation_accept")
    @patch("application.access_control.services.oidc_authentication.OIDCAuthentication._synchronize_groups")
    def test_create_user_invitation_acceptance_error_rolls_back(self, synchronize_groups_mock, invitation_accept_mock):
        # User.save is NOT mocked: the whole provisioning must roll back for this test to be meaningful
        invitation_accept_mock.side_effect = Exception("invitation acceptance failed")

        oidc_authentication = OIDCAuthentication()
        payload = {
            "preferred_username": "invited_user_rollback",
            "given_name": "test_first_name",
            "family_name": "test_last_name",
            "name": "test_full_name",
            "email": "invited_rollback@example.com",
            "groups": ["test_group_1"],
        }

        with self.assertRaises(Exception):
            oidc_authentication._create_user("invited_user_rollback", payload)

        self.assertIsNone(
            User.objects.filter(username="invited_user_rollback").first(),
            "user creation must roll back when invitation acceptance fails",
        )
