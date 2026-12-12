from unittest.mock import patch

from rest_framework.exceptions import ValidationError

from application.commons.api.serializers import SettingsSerializer
from application.commons.models import Settings
from unittests.base_test_case import BaseTestCase

SCANCODEIO_SETTINGS = {
    "scancodeio_base_url": "http://nginx",
    "scancodeio_api_key": "api_key",
    "scancodeio_webhook_base_url": "http://backend:8000",
}

BASE_URL_FIELDS = ["vulnerablecode_base_url", "scancodeio_base_url", "scancodeio_webhook_base_url"]


class TestSettingsSerializer(BaseTestCase):
    def test_scancodeio_enabled_with_all_settings(self):
        serializer = SettingsSerializer(
            Settings(), data={"feature_scancodeio_integration": True, **SCANCODEIO_SETTINGS}, partial=True
        )

        self.assertTrue(serializer.is_valid())

    def test_scancodeio_enabled_without_settings(self):
        serializer = SettingsSerializer(
            Settings(),
            data={
                "feature_scancodeio_integration": True,
                "scancodeio_base_url": "",
                "scancodeio_api_key": "",
                "scancodeio_webhook_base_url": "",
            },
            partial=True,
        )

        self.assertFalse(serializer.is_valid())
        self.assertEqual(
            serializer.errors,
            {
                "scancodeio_base_url": [
                    "ScanCode.io base URL is required when the ScanCode.io integration is enabled."
                ],
                "scancodeio_api_key": ["ScanCode.io API key is required when the ScanCode.io integration is enabled."],
                "scancodeio_webhook_base_url": [
                    "SecObserve URL for ScanCode.io webhooks is required when the ScanCode.io integration is enabled."
                ],
            },
        )

    def test_scancodeio_enabled_with_one_setting_missing(self):
        serializer = SettingsSerializer(
            Settings(),
            data={"feature_scancodeio_integration": True, **SCANCODEIO_SETTINGS, "scancodeio_api_key": ""},
            partial=True,
        )

        self.assertFalse(serializer.is_valid())
        self.assertEqual(list(serializer.errors.keys()), ["scancodeio_api_key"])

    def test_scancodeio_disabled_without_settings(self):
        serializer = SettingsSerializer(
            Settings(),
            data={
                "feature_scancodeio_integration": False,
                "scancodeio_base_url": "",
                "scancodeio_api_key": "",
                "scancodeio_webhook_base_url": "",
            },
            partial=True,
        )

        self.assertTrue(serializer.is_valid())

    def test_scancodeio_partial_update_with_stored_settings(self):
        serializer = SettingsSerializer(
            Settings(**SCANCODEIO_SETTINGS), data={"feature_scancodeio_integration": True}, partial=True
        )

        self.assertTrue(serializer.is_valid())

    def test_scancodeio_partial_update_without_stored_settings(self):
        serializer = SettingsSerializer(Settings(), data={"feature_scancodeio_integration": True}, partial=True)

        self.assertFalse(serializer.is_valid())
        self.assertEqual(
            set(serializer.errors.keys()),
            {"scancodeio_base_url", "scancodeio_api_key", "scancodeio_webhook_base_url"},
        )

    def test_scancodeio_partial_update_clearing_setting_of_enabled_integration(self):
        serializer = SettingsSerializer(
            Settings(feature_scancodeio_integration=True, **SCANCODEIO_SETTINGS),
            data={"scancodeio_base_url": ""},
            partial=True,
        )

        self.assertFalse(serializer.is_valid())
        self.assertEqual(list(serializer.errors.keys()), ["scancodeio_base_url"])

    def test_base_urls_valid(self):
        for url in [
            "",
            "http://nginx",
            "http://backend:8000",
            "http://localhost:8000",
            "http://10.0.0.1",
            "https://scancode.example.com/",
            "https://example.com/scancode",
            "HTTPS://example.com",
        ]:
            for field in BASE_URL_FIELDS:
                serializer = SettingsSerializer(Settings(), data={field: url}, partial=True)

                self.assertTrue(serializer.is_valid(), f"{field}: {url}: {serializer.errors}")

    def test_base_urls_invalid(self):
        for url in [
            "nginx",
            "//nginx",
            "file:///etc/passwd",
            "ftp://example.com",
            "javascript:alert(1)//",
            "http://",
            "http://:8000",
            "http://example.com:port",
            "http://[::1",
            "http://user:password@example.com",
            "http://user@example.com",
            "http://example.com\\@evil.test",
            "http://example.com/?a=b",
            "http://example.com/?",
            "http://example.com/#",
            "http://evil.test/secret#",
            "http://exa mple.com",
        ]:
            for field in BASE_URL_FIELDS:
                serializer = SettingsSerializer(Settings(), data={field: url}, partial=True)

                self.assertFalse(serializer.is_valid(), f"{field}: {url}")
                self.assertEqual(
                    serializer.errors, {field: ["Enter an http(s) URL without credentials, query or fragment."]}
                )

    def test_feature_full_text_search_serialized(self):
        self.assertTrue(SettingsSerializer(Settings(feature_full_text_search=True)).data["feature_full_text_search"])

    def test_feature_full_text_search_not_writable(self):
        serializer = SettingsSerializer(Settings(), data={"feature_full_text_search": True}, partial=True)

        self.assertTrue(serializer.is_valid())
        self.assertNotIn("feature_full_text_search", serializer.validated_data)

    def test_validate_apply_rules_epss_step(self):
        serializer = SettingsSerializer(Settings.load(), data={"apply_rules_epss_step": "0"}, partial=True)
        self.assertFalse(serializer.is_valid())
        self.assertIn("apply_rules_epss_step", serializer.errors)

        serializer = SettingsSerializer(Settings.load(), data={"apply_rules_epss_step": "0.5"}, partial=True)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_validate_rule_refresh_cycle_days(self):
        serializer = SettingsSerializer(Settings.load(), data={"rule_refresh_cycle_days": -1}, partial=True)
        self.assertFalse(serializer.is_valid())
        self.assertIn("rule_refresh_cycle_days", serializer.errors)

        serializer = SettingsSerializer(Settings.load(), data={"rule_refresh_cycle_days": 0}, partial=True)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_security_gate_priority_thresholds_invalid(self):
        with self.assertRaisesRegex(ValidationError, "between 1 and 99"):
            SettingsSerializer().validate({"security_gate_priority_thresholds": [{"priority": 0, "threshold": 0}]})

    def test_security_gate_priority_thresholds_sorted(self):
        data = SettingsSerializer().validate(
            {
                "security_gate_priority_thresholds": [
                    {"priority": 2, "threshold": 1},
                    {"priority": 1, "threshold": 0},
                ]
            }
        )

        self.assertEqual(
            [{"priority": 1, "threshold": 0}, {"priority": 2, "threshold": 1}],
            data["security_gate_priority_thresholds"],
        )

    def test_invalid_exempt_branches(self):
        serializer = SettingsSerializer(
            Settings(), data={"branch_housekeeping_exempt_branches": "release/("}, partial=True
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("not a valid regular expression", str(serializer.errors["branch_housekeeping_exempt_branches"]))

    def test_internal_components(self):
        serializer = SettingsSerializer(
            Settings(),
            data={"internal_components": "pkg:npm/%40myscope/\n\npkg:maven/com\\.mycompany\\."},
            partial=True,
        )

        self.assertTrue(serializer.is_valid())

    def test_invalid_internal_components(self):
        serializer = SettingsSerializer(
            Settings(), data={"internal_components": "pkg:npm/%40myscope/\npkg:maven/(com"}, partial=True
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("not a valid regular expression", str(serializer.errors["internal_components"]))

    @patch.dict("os.environ", {"OIDC_LOGIN_ALLOWED_GROUPS": "group_1,group_2"})
    def test_oidc_login_allowed_groups_from_environment(self):
        serializer = SettingsSerializer(Settings(), data={"oidc_login_allowed_groups": "other"}, partial=True)

        self.assertTrue(serializer.is_valid())
        self.assertNotIn("oidc_login_allowed_groups", serializer.validated_data)
        self.assertEqual("group_1,group_2", SettingsSerializer(Settings()).data["oidc_login_allowed_groups"])
