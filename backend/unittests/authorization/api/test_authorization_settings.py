import os
from unittest.mock import patch

from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)


class TestAuthorizationSettings(TestAuthorizationBase):

    def test_authorization_settings(self):
        expected_data = "{'id': 1, 'oidc_login_restriction_groups_locked': False, 'security_gate_active': True, 'security_gate_threshold_critical': 0, 'security_gate_threshold_high': 0, 'security_gate_threshold_medium': 99999, 'security_gate_threshold_low': 99999, 'security_gate_threshold_none': 99999, 'security_gate_threshold_unknown': 99999, 'security_gate_priority_thresholds': [], 'jwt_validity_duration_user': 168, 'jwt_validity_duration_superuser': 24, 'internal_users': '', 'oidc_login_restriction_groups': '', 'base_url_frontend': '', 'date_format': 'BROWSER', 'exception_ms_teams_webhook': '', 'exception_slack_webhook': '', 'exception_rate_limit': 3600, 'email_from': '', 'exception_email_to': '', 'observation_title_notification_ms_teams_webhook': '', 'observation_title_notification_slack_webhook': '', 'observation_title_notification_email_to': '', 'observation_title_notification_min_severity': '', 'observation_title_notification_min_priority': None, 'observation_title_notification_parser_type': '', 'background_product_metrics_interval_minutes': 5, 'background_epss_import_crontab_minute': 0, 'background_epss_import_crontab_hour': 3, 'branch_housekeeping_crontab_minute': 0, 'branch_housekeeping_crontab_hour': 2, 'branch_housekeeping_active': True, 'branch_housekeeping_keep_inactive_days': 30, 'branch_housekeeping_exempt_branches': '', 'branch_housekeeping_automatic_scans_keep_active': True, 'feature_vex': False, 'vex_justification_style': 'CSAF/OpenVEX', 'feature_disable_user_login': False, 'feature_general_rules_need_approval': False, 'risk_acceptance_expiry_days': 30, 'risk_acceptance_expiry_crontab_minute': 0, 'risk_acceptance_expiry_crontab_hour': 1, 'feature_automatic_api_import': True, 'api_import_crontab_minute': 0, 'api_import_crontab_hour': 4, 'password_validator_minimum_length': 8, 'password_validator_attribute_similarity': True, 'password_validator_common_passwords': True, 'password_validator_not_numeric': True, 'feature_license_management': True, 'license_import_crontab_minute': 30, 'license_import_crontab_hour': 1, 'feature_automatic_osv_scanning': True, 'feature_automatic_vulnerablecode_scanning': False, 'vulnerablecode_base_url': '', 'vulnerablecode_api_key': '', 'vulnerablecode_cache_ttl_hours': 23, 'feature_scancodeio_integration': False, 'scancodeio_base_url': '', 'scancodeio_api_key': '', 'scancodeio_webhook_base_url': '', 'feature_exploit_information': True, 'exploit_information_max_age_years': 10, 'feature_apply_rules_after_epss_import': False, 'apply_rules_epss_step': '1.000', 'rule_refresh_cycle_days': 7, 'periodic_task_max_entries': 10, 'oidc_clock_skew': 0, 'oidc_strict_audience': True, 'oidc_api_token_max_authentication_age': 5, 'observation_count_from_metrics': False, 'feature_cross_scanner_deduplication': False, 'feature_show_product_header_chips': False, 'feature_audit_trail': True, 'feature_full_text_search': False, 'observation_title_notification_status_list': []}"
        self._test_api(APITest("db_admin", "get", "/api/settings/1/", None, 200, expected_data))

        self._test_api(APITest("db_internal_write", "get", "/api/settings/1/", None, 403, None))

        post_data = {"security_gate_threshold_critical": 1234}
        expected_data = "{'id': 1, 'oidc_login_restriction_groups_locked': False, 'security_gate_active': True, 'security_gate_threshold_critical': 1234, 'security_gate_threshold_high': 0, 'security_gate_threshold_medium': 99999, 'security_gate_threshold_low': 99999, 'security_gate_threshold_none': 99999, 'security_gate_threshold_unknown': 99999, 'security_gate_priority_thresholds': [], 'jwt_validity_duration_user': 168, 'jwt_validity_duration_superuser': 24, 'internal_users': '', 'oidc_login_restriction_groups': '', 'base_url_frontend': '', 'date_format': 'BROWSER', 'exception_ms_teams_webhook': '', 'exception_slack_webhook': '', 'exception_rate_limit': 3600, 'email_from': '', 'exception_email_to': '', 'observation_title_notification_ms_teams_webhook': '', 'observation_title_notification_slack_webhook': '', 'observation_title_notification_email_to': '', 'observation_title_notification_min_severity': '', 'observation_title_notification_min_priority': None, 'observation_title_notification_parser_type': '', 'background_product_metrics_interval_minutes': 5, 'background_epss_import_crontab_minute': 0, 'background_epss_import_crontab_hour': 3, 'branch_housekeeping_crontab_minute': 0, 'branch_housekeeping_crontab_hour': 2, 'branch_housekeeping_active': True, 'branch_housekeeping_keep_inactive_days': 30, 'branch_housekeeping_exempt_branches': '', 'branch_housekeeping_automatic_scans_keep_active': True, 'feature_vex': False, 'vex_justification_style': 'CSAF/OpenVEX', 'feature_disable_user_login': False, 'feature_general_rules_need_approval': False, 'risk_acceptance_expiry_days': 30, 'risk_acceptance_expiry_crontab_minute': 0, 'risk_acceptance_expiry_crontab_hour': 1, 'feature_automatic_api_import': True, 'api_import_crontab_minute': 0, 'api_import_crontab_hour': 4, 'password_validator_minimum_length': 8, 'password_validator_attribute_similarity': True, 'password_validator_common_passwords': True, 'password_validator_not_numeric': True, 'feature_license_management': True, 'license_import_crontab_minute': 30, 'license_import_crontab_hour': 1, 'feature_automatic_osv_scanning': True, 'feature_automatic_vulnerablecode_scanning': False, 'vulnerablecode_base_url': '', 'vulnerablecode_api_key': '', 'vulnerablecode_cache_ttl_hours': 23, 'feature_scancodeio_integration': False, 'scancodeio_base_url': '', 'scancodeio_api_key': '', 'scancodeio_webhook_base_url': '', 'feature_exploit_information': True, 'exploit_information_max_age_years': 10, 'feature_apply_rules_after_epss_import': False, 'apply_rules_epss_step': '1.000', 'rule_refresh_cycle_days': 7, 'periodic_task_max_entries': 10, 'oidc_clock_skew': 0, 'oidc_strict_audience': True, 'oidc_api_token_max_authentication_age': 5, 'observation_count_from_metrics': False, 'feature_cross_scanner_deduplication': False, 'feature_show_product_header_chips': False, 'feature_audit_trail': True, 'feature_full_text_search': False, 'observation_title_notification_status_list': []}"
        self._test_api(
            APITest(
                "db_admin",
                "patch",
                "/api/settings/1/",
                post_data,
                200,
                expected_data,
            )
        )

        post_data = {"security_gate_threshold_critical": 1234}
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                "/api/settings/1/",
                post_data,
                403,
                None,
            )
        )

    def test_oidc_login_restriction_groups_locked_by_env(self):
        # The env variable OIDC_LOGIN_RESTRICTION_GROUPS locks the setting and overrides it
        with patch.dict(os.environ, {"OIDC_LOGIN_RESTRICTION_GROUPS": "group_1"}):
            # GET shows the locked flag
            expected_data = "{'id': 1, 'oidc_login_restriction_groups_locked': True, 'security_gate_active': True, 'security_gate_threshold_critical': 0, 'security_gate_threshold_high': 0, 'security_gate_threshold_medium': 99999, 'security_gate_threshold_low': 99999, 'security_gate_threshold_none': 99999, 'security_gate_threshold_unknown': 99999, 'security_gate_priority_thresholds': [], 'jwt_validity_duration_user': 168, 'jwt_validity_duration_superuser': 24, 'internal_users': '', 'oidc_login_restriction_groups': '', 'base_url_frontend': '', 'date_format': 'BROWSER', 'exception_ms_teams_webhook': '', 'exception_slack_webhook': '', 'exception_rate_limit': 3600, 'email_from': '', 'exception_email_to': '', 'observation_title_notification_ms_teams_webhook': '', 'observation_title_notification_slack_webhook': '', 'observation_title_notification_email_to': '', 'observation_title_notification_min_severity': '', 'observation_title_notification_min_priority': None, 'observation_title_notification_parser_type': '', 'background_product_metrics_interval_minutes': 5, 'background_epss_import_crontab_minute': 0, 'background_epss_import_crontab_hour': 3, 'branch_housekeeping_crontab_minute': 0, 'branch_housekeeping_crontab_hour': 2, 'branch_housekeeping_active': True, 'branch_housekeeping_keep_inactive_days': 30, 'branch_housekeeping_exempt_branches': '', 'branch_housekeeping_automatic_scans_keep_active': True, 'feature_vex': False, 'vex_justification_style': 'CSAF/OpenVEX', 'feature_disable_user_login': False, 'feature_general_rules_need_approval': False, 'risk_acceptance_expiry_days': 30, 'risk_acceptance_expiry_crontab_minute': 0, 'risk_acceptance_expiry_crontab_hour': 1, 'feature_automatic_api_import': True, 'api_import_crontab_minute': 0, 'api_import_crontab_hour': 4, 'password_validator_minimum_length': 8, 'password_validator_attribute_similarity': True, 'password_validator_common_passwords': True, 'password_validator_not_numeric': True, 'feature_license_management': True, 'license_import_crontab_minute': 30, 'license_import_crontab_hour': 1, 'feature_automatic_osv_scanning': True, 'feature_automatic_vulnerablecode_scanning': False, 'vulnerablecode_base_url': '', 'vulnerablecode_api_key': '', 'vulnerablecode_cache_ttl_hours': 23, 'feature_scancodeio_integration': False, 'scancodeio_base_url': '', 'scancodeio_api_key': '', 'scancodeio_webhook_base_url': '', 'feature_exploit_information': True, 'exploit_information_max_age_years': 10, 'feature_apply_rules_after_epss_import': False, 'apply_rules_epss_step': '1.000', 'rule_refresh_cycle_days': 7, 'periodic_task_max_entries': 10, 'oidc_clock_skew': 0, 'oidc_strict_audience': True, 'oidc_api_token_max_authentication_age': 5, 'observation_count_from_metrics': False, 'feature_cross_scanner_deduplication': False, 'feature_show_product_header_chips': False, 'feature_audit_trail': True, 'feature_full_text_search': False, 'observation_title_notification_status_list': []}"
            self._test_api(APITest("db_admin", "get", "/api/settings/1/", None, 200, expected_data))

            # PATCH including oidc_login_restriction_groups fails with a validation error
            post_data = {"oidc_login_restriction_groups": "group_2"}
            self._test_api(
                APITest(
                    "db_admin",
                    "patch",
                    "/api/settings/1/",
                    post_data,
                    400,
                    "{'message': 'Oidc login restriction groups: OIDC login restriction groups is managed by the "
                    "environment variable OIDC_LOGIN_RESTRICTION_GROUPS and cannot be changed in the settings.'}",
                )
            )

            # PATCH without oidc_login_restriction_groups still succeeds
            expected_data = "{'id': 1, 'oidc_login_restriction_groups_locked': True, 'security_gate_active': True, 'security_gate_threshold_critical': 0, 'security_gate_threshold_high': 0, 'security_gate_threshold_medium': 99999, 'security_gate_threshold_low': 99999, 'security_gate_threshold_none': 99999, 'security_gate_threshold_unknown': 99999, 'security_gate_priority_thresholds': [], 'jwt_validity_duration_user': 168, 'jwt_validity_duration_superuser': 24, 'internal_users': '', 'oidc_login_restriction_groups': '', 'base_url_frontend': 'http://nginx', 'date_format': 'BROWSER', 'exception_ms_teams_webhook': '', 'exception_slack_webhook': '', 'exception_rate_limit': 3600, 'email_from': '', 'exception_email_to': '', 'observation_title_notification_ms_teams_webhook': '', 'observation_title_notification_slack_webhook': '', 'observation_title_notification_email_to': '', 'observation_title_notification_min_severity': '', 'observation_title_notification_min_priority': None, 'observation_title_notification_parser_type': '', 'background_product_metrics_interval_minutes': 5, 'background_epss_import_crontab_minute': 0, 'background_epss_import_crontab_hour': 3, 'branch_housekeeping_crontab_minute': 0, 'branch_housekeeping_crontab_hour': 2, 'branch_housekeeping_active': True, 'branch_housekeeping_keep_inactive_days': 30, 'branch_housekeeping_exempt_branches': '', 'branch_housekeeping_automatic_scans_keep_active': True, 'feature_vex': False, 'vex_justification_style': 'CSAF/OpenVEX', 'feature_disable_user_login': False, 'feature_general_rules_need_approval': False, 'risk_acceptance_expiry_days': 30, 'risk_acceptance_expiry_crontab_minute': 0, 'risk_acceptance_expiry_crontab_hour': 1, 'feature_automatic_api_import': True, 'api_import_crontab_minute': 0, 'api_import_crontab_hour': 4, 'password_validator_minimum_length': 8, 'password_validator_attribute_similarity': True, 'password_validator_common_passwords': True, 'password_validator_not_numeric': True, 'feature_license_management': True, 'license_import_crontab_minute': 30, 'license_import_crontab_hour': 1, 'feature_automatic_osv_scanning': True, 'feature_automatic_vulnerablecode_scanning': False, 'vulnerablecode_base_url': '', 'vulnerablecode_api_key': '', 'vulnerablecode_cache_ttl_hours': 23, 'feature_scancodeio_integration': False, 'scancodeio_base_url': '', 'scancodeio_api_key': '', 'scancodeio_webhook_base_url': '', 'feature_exploit_information': True, 'exploit_information_max_age_years': 10, 'feature_apply_rules_after_epss_import': False, 'apply_rules_epss_step': '1.000', 'rule_refresh_cycle_days': 7, 'periodic_task_max_entries': 10, 'oidc_clock_skew': 0, 'oidc_strict_audience': True, 'oidc_api_token_max_authentication_age': 5, 'observation_count_from_metrics': False, 'feature_cross_scanner_deduplication': False, 'feature_show_product_header_chips': False, 'feature_audit_trail': True, 'feature_full_text_search': False, 'observation_title_notification_status_list': []}"
            post_data = {"base_url_frontend": "http://nginx"}
            self._test_api(
                APITest(
                    "db_admin",
                    "patch",
                    "/api/settings/1/",
                    post_data,
                    200,
                    expected_data,
                )
            )

        # Without the env variable the setting can be written again
        post_data = {"oidc_login_restriction_groups": "group_1,group_2"}
        self._test_api(
            APITest(
                "db_admin",
                "patch",
                "/api/settings/1/",
                post_data,
                200,
                None,
            )
        )
