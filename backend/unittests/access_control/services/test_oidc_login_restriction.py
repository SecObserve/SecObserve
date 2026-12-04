import os
from unittest.mock import patch

from application.access_control.services.oidc_login_restriction import (
    get_effective_login_restriction_groups,
    oidc_login_allowed,
)
from unittests.base_test_case import BaseTestCase

RESTRICTION_ENV = "OIDC_LOGIN_RESTRICTION_GROUPS"


class TestOidcLoginRestriction(BaseTestCase):
    @patch.dict(os.environ, {RESTRICTION_ENV: ""})
    def test_restriction_off_when_env_empty(self):
        self.assertEqual(set(), get_effective_login_restriction_groups())
        self.assertTrue(oidc_login_allowed([]))
        self.assertTrue(oidc_login_allowed(["any_group"]))

    def test_restriction_off_when_env_missing(self):
        with patch.dict(os.environ):
            os.environ.pop(RESTRICTION_ENV, None)
            self.assertEqual(set(), get_effective_login_restriction_groups())
            self.assertTrue(oidc_login_allowed(["any_group"]))

    @patch.dict(os.environ, {RESTRICTION_ENV: "group_1, group_2"})
    def test_env_restriction(self):
        self.assertEqual({"group_1", "group_2"}, get_effective_login_restriction_groups())
        self.assertTrue(oidc_login_allowed(["group_1"]))
        self.assertFalse(oidc_login_allowed(["other_group"]))

    @patch.dict(os.environ, {RESTRICTION_ENV: "GN@VNG.COM.VN"})
    def test_case_insensitive_match(self):
        self.assertTrue(oidc_login_allowed(["gn@vng.com.vn"]))
        self.assertTrue(oidc_login_allowed(["GN@VNG.COM.VN"]))
        self.assertFalse(oidc_login_allowed(["other_group"]))

    @patch.dict(os.environ, {RESTRICTION_ENV: "group_1,group_2"})
    def test_non_member_denied(self):
        self.assertFalse(oidc_login_allowed(["group_3"]))
        self.assertFalse(oidc_login_allowed(["group_1_x"]))

    @patch.dict(os.environ, {RESTRICTION_ENV: "group_1"})
    def test_missing_or_empty_claim_denied_when_restriction_active(self):
        self.assertFalse(oidc_login_allowed([]))

    @patch.dict(os.environ, {RESTRICTION_ENV: " group_1 , , GROUP_2 ,, "})
    def test_whitespace_and_empty_entries_ignored(self):
        self.assertEqual({"group_1", "group_2"}, get_effective_login_restriction_groups())
        self.assertTrue(oidc_login_allowed(["group_1"]))
        self.assertTrue(oidc_login_allowed(["group_2"]))
        self.assertTrue(oidc_login_allowed([" group_2 "]))
