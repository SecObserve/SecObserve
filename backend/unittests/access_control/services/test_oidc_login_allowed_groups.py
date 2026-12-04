import os
from unittest.mock import patch

from application.access_control.services.oidc_login_allowed_groups import (
    get_oidc_login_allowed_groups,
    oidc_login_allowed,
)
from unittests.base_test_case import BaseTestCase

ALLOWED_GROUPS_ENV = "OIDC_LOGIN_ALLOWED_GROUPS"


class TestOidcLoginAllowedGroups(BaseTestCase):
    @patch.dict(os.environ, {ALLOWED_GROUPS_ENV: ""})
    def test_all_allowed_when_env_empty(self):
        self.assertEqual(set(), get_oidc_login_allowed_groups())
        self.assertTrue(oidc_login_allowed([]))
        self.assertTrue(oidc_login_allowed(["any_group"]))

    def test_all_allowed_when_env_missing(self):
        with patch.dict(os.environ):
            os.environ.pop(ALLOWED_GROUPS_ENV, None)
            self.assertEqual(set(), get_oidc_login_allowed_groups())
            self.assertTrue(oidc_login_allowed(["any_group"]))

    @patch.dict(os.environ, {ALLOWED_GROUPS_ENV: "group_1, group_2"})
    def test_env_allowed_groups(self):
        self.assertEqual({"group_1", "group_2"}, get_oidc_login_allowed_groups())
        self.assertTrue(oidc_login_allowed(["group_1"]))
        self.assertFalse(oidc_login_allowed(["other_group"]))

    @patch.dict(os.environ, {ALLOWED_GROUPS_ENV: "GN@VNG.COM.VN"})
    def test_case_insensitive_match(self):
        self.assertTrue(oidc_login_allowed(["gn@vng.com.vn"]))
        self.assertTrue(oidc_login_allowed(["GN@VNG.COM.VN"]))
        self.assertFalse(oidc_login_allowed(["other_group"]))

    @patch.dict(os.environ, {ALLOWED_GROUPS_ENV: "group_1,group_2"})
    def test_non_member_denied(self):
        self.assertFalse(oidc_login_allowed(["group_3"]))
        self.assertFalse(oidc_login_allowed(["group_1_x"]))

    @patch.dict(os.environ, {ALLOWED_GROUPS_ENV: "group_1"})
    def test_missing_or_empty_claim_denied_when_groups_configured(self):
        self.assertFalse(oidc_login_allowed([]))

    @patch.dict(os.environ, {ALLOWED_GROUPS_ENV: " group_1 , , GROUP_2 ,, "})
    def test_whitespace_and_empty_entries_ignored(self):
        self.assertEqual({"group_1", "group_2"}, get_oidc_login_allowed_groups())
        self.assertTrue(oidc_login_allowed(["group_1"]))
        self.assertTrue(oidc_login_allowed(["group_2"]))
        self.assertTrue(oidc_login_allowed([" group_2 "]))
