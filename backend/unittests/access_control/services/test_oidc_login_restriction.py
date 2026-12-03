import os
from unittest.mock import patch

from application.access_control.services.oidc_login_restriction import (
    get_effective_login_restriction_groups,
    oidc_login_allowed,
)
from application.commons.models import Settings
from unittests.base_test_case import BaseTestCase

RESTRICTION_ENV = "OIDC_LOGIN_RESTRICTION_GROUPS"


class TestOidcLoginRestriction(BaseTestCase):
    @staticmethod
    def _settings_with_restriction(value: str) -> Settings:
        settings = Settings()
        settings.oidc_login_restriction_groups = value
        return settings

    def test_restriction_off_when_both_layers_empty(self):
        # Neither the environment variable nor a Settings attribute is set,
        # so the feature is expected to be off (also covers the case before the
        # Settings field exists at all).
        settings = Settings()

        with patch.dict(os.environ, {RESTRICTION_ENV: ""}):
            self.assertEqual(set(), get_effective_login_restriction_groups(settings))
            self.assertTrue(oidc_login_allowed([], settings))
            self.assertTrue(oidc_login_allowed(["any_group"], settings))

    def test_env_var_overrides_settings(self):
        settings = self._settings_with_restriction("other_group")

        with patch.dict(os.environ, {RESTRICTION_ENV: "group_1, group_2"}):
            self.assertEqual({"group_1", "group_2"}, get_effective_login_restriction_groups(settings))
            self.assertTrue(oidc_login_allowed(["group_1"], settings))
            self.assertFalse(oidc_login_allowed(["other_group"], settings))

    def test_settings_only_restriction(self):
        settings = self._settings_with_restriction("group_1")

        with patch.dict(os.environ, {RESTRICTION_ENV: ""}):
            self.assertEqual({"group_1"}, get_effective_login_restriction_groups(settings))
            self.assertTrue(oidc_login_allowed(["group_1"], settings))

    def test_case_insensitive_match(self):
        settings = self._settings_with_restriction("GN@VNG.COM.VN")

        with patch.dict(os.environ, {RESTRICTION_ENV: ""}):
            self.assertTrue(oidc_login_allowed(["gn@vng.com.vn"], settings))
            self.assertTrue(oidc_login_allowed(["GN@VNG.COM.VN"], settings))
            self.assertFalse(oidc_login_allowed(["other_group"], settings))

    def test_non_member_denied(self):
        settings = self._settings_with_restriction("group_1,group_2")

        with patch.dict(os.environ, {RESTRICTION_ENV: ""}):
            self.assertFalse(oidc_login_allowed(["group_3"], settings))
            self.assertFalse(oidc_login_allowed(["group_1_x"], settings))

    def test_missing_or_empty_claim_denied_when_restriction_active(self):
        settings = self._settings_with_restriction("group_1")

        with patch.dict(os.environ, {RESTRICTION_ENV: ""}):
            self.assertFalse(oidc_login_allowed([], settings))

    def test_whitespace_and_empty_entries_ignored(self):
        settings = self._settings_with_restriction(" group_1 , , GROUP_2 ,, ")

        with patch.dict(os.environ, {RESTRICTION_ENV: ""}):
            self.assertEqual({"group_1", "group_2"}, get_effective_login_restriction_groups(settings))
            self.assertTrue(oidc_login_allowed(["group_1"], settings))
            self.assertTrue(oidc_login_allowed(["group_2"], settings))
            self.assertTrue(oidc_login_allowed([" group_2 "], settings))
