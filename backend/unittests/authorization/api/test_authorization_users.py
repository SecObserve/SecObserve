from unittest.mock import patch

from rest_framework.test import APIClient

from application.access_control.models import Instance_Permission, User
from application.authorization.services.roles_permissions import (
    Instance_Areas,
    Instance_Roles,
)
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)


class TestAuthorizationUsers(TestAuthorizationBase):
    def test_authorization_users(self):
        expected_data = "{'count': 5, 'next': None, 'previous': None, 'results': [{'id': 1, 'username': 'db_admin', 'first_name': '', 'last_name': '', 'full_name': 'db_admin', 'email': '', 'is_active': True, 'is_superuser': True, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>, <Permissions.General_Rule_Edit: 8002>, <Permissions.General_Rule_Delete: 8003>, <Permissions.General_Rule_Create: 8004>, <Permissions.General_Rule_Approval: 8005>, <Permissions.VEX_Document_View: 8101>, <Permissions.VEX_Document_Delete: 8102>, <Permissions.VEX_Document_Import: 8103>, <Permissions.VEX_Counter_Edit: 8202>, <Permissions.VEX_Counter_Delete: 8203>, <Permissions.VEX_Counter_Create: 8204>, <Permissions.Global_Webhook_View: 8301>, <Permissions.Global_Webhook_Edit: 8302>, <Permissions.Global_Webhook_Delete: 8303>, <Permissions.Global_Webhook_Create: 8304>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-04T11:09:18.495000+01:00', 'has_password': True, 'has_instance_permissions': False}, {'id': 2, 'username': 'db_internal_write', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_write', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:24:53+01:00', 'has_password': False, 'has_instance_permissions': False}, {'id': 3, 'username': 'db_internal_read', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_read', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:25:06+01:00', 'has_password': False, 'has_instance_permissions': False}, {'id': 4, 'username': 'db_external', 'first_name': '', 'last_name': '', 'full_name': 'db_external', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': True, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-12T19:48:08.514000+01:00', 'has_password': False, 'has_instance_permissions': False}, {'id': 6, 'username': 'db_product_group_user', 'first_name': '', 'last_name': '', 'full_name': 'db_product_group_user', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-04T11:09:18.495000+01:00', 'has_password': True, 'has_instance_permissions': False}]}"
        self._test_api(APITest("db_admin", "get", "/api/users/", None, 200, expected_data))

        expected_data = "{'count': 5, 'next': None, 'previous': None, 'results': [{'id': 1, 'username': 'db_admin', 'full_name': 'db_admin'}, {'id': 2, 'username': 'db_internal_write', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_write', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:24:53+01:00', 'has_password': False}, {'id': 3, 'username': 'db_internal_read', 'full_name': 'db_internal_read'}, {'id': 4, 'username': 'db_external', 'full_name': 'db_external'}, {'id': 6, 'username': 'db_product_group_user', 'full_name': 'db_product_group_user'}]}"
        expected_data_product_group = "{'count': 5, 'next': None, 'previous': None, 'results': [{'id': 1, 'username': 'db_admin', 'full_name': 'db_admin'}, {'id': 2, 'username': 'db_internal_write', 'full_name': 'db_internal_write'}, {'id': 3, 'username': 'db_internal_read', 'full_name': 'db_internal_read'}, {'id': 4, 'username': 'db_external', 'full_name': 'db_external'}, {'id': 6, 'username': 'db_product_group_user', 'first_name': '', 'last_name': '', 'full_name': 'db_product_group_user', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-04T11:09:18.495000+01:00', 'has_password': True}]}"
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/users/",
                None,
                200,
                expected_data,
                False,
                expected_data_product_group,
            )
        )

        expected_data = "{'id': 1, 'username': 'db_admin', 'full_name': 'db_admin'}"
        self._test_api(APITest("db_internal_write", "get", "/api/users/1/", None, 200, expected_data))

        expected_data = "{'id': 2, 'username': 'db_internal_write', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_write', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:24:53+01:00', 'has_password': False, 'has_authorization_groups': True, 'has_product_group_members': False, 'has_product_members': True, 'has_api_tokens': False, 'has_instance_permissions': False, 'has_product_notifications': False, 'notification_email_active': True, 'notification_ms_teams_active': False, 'notification_slack_active': False, 'notification_ms_teams_webhook': '', 'notification_slack_webhook': ''}"
        expected_data_product_group = "{'id': 2, 'username': 'db_internal_write', 'full_name': 'db_internal_write'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/users/2/",
                None,
                200,
                expected_data,
                False,
                expected_data_product_group,
            )
        )

        expected_data = "{'message': 'No User matches the given query.'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/users/99999/",
                None,
                404,
                expected_data,
            )
        )

        expected_data = "{'count': 2, 'next': None, 'previous': None, 'results': [{'id': 3, 'username': 'db_internal_read', 'full_name': 'db_internal_read'}, {'id': 4, 'username': 'db_external', 'first_name': '', 'last_name': '', 'full_name': 'db_external', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': True, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-12T19:48:08.514000+01:00', 'has_password': False}]}"
        self._test_api(APITest("db_external", "get", "/api/users/", None, 200, expected_data))
        expected_data = "{'id': 4, 'username': 'db_external', 'first_name': '', 'last_name': '', 'full_name': 'db_external', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': True, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-12T19:48:08.514000+01:00', 'has_password': False, 'has_authorization_groups': False, 'has_product_group_members': False, 'has_product_members': True, 'has_api_tokens': False, 'has_instance_permissions': False, 'has_product_notifications': False, 'notification_email_active': True, 'notification_ms_teams_active': False, 'notification_slack_active': False, 'notification_ms_teams_webhook': '', 'notification_slack_webhook': ''}"
        self._test_api(APITest("db_external", "get", "/api/users/4/", None, 200, expected_data))
        expected_data = "{'id': 3, 'username': 'db_internal_read', 'full_name': 'db_internal_read'}"
        self._test_api(APITest("db_external", "get", "/api/users/3/", None, 200, expected_data))
        expected_data = "{'message': 'No User matches the given query.'}"
        self._test_api(APITest("db_external", "get", "/api/users/2/", None, 404, expected_data))

        expected_data = "{'id': 7, 'username': 'test_user', 'first_name': '', 'last_name': '', 'full_name': 'string', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None}"
        self._test_api(
            APITest(
                "db_admin",
                "post",
                "/api/users/",
                {
                    "username": "test_user",
                    "full_name": "string",
                },
                201,
                expected_data,
                no_second_user=True,
            )
        )

        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "post",
                "/api/users/",
                {
                    "username": "test_user",
                    "full_name": "string",
                },
                403,
                expected_data,
                no_second_user=True,
            )
        )

        expected_data = "{'id': 7, 'username': 'test_user', 'first_name': '', 'last_name': '', 'full_name': 'changed_string', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None}"
        self._test_api(
            APITest(
                "db_admin",
                "patch",
                "/api/users/7/",
                {"full_name": "changed_string"},
                200,
                expected_data,
                no_second_user=True,
            )
        )

        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                "/api/users/7/",
                {"full_name": "changed_string"},
                403,
                expected_data,
                no_second_user=True,
            )
        )

        self._test_api(
            APITest(
                "db_internal_write",
                "delete",
                "/api/users/7/",
                None,
                403,
                None,
                no_second_user=True,
            )
        )

        self._test_api(
            APITest(
                "db_admin",
                "delete",
                "/api/users/7/",
                None,
                204,
                None,
                no_second_user=True,
            )
        )

        expected_data = "{'message': 'You cannot delete yourself'}"
        self._test_api(
            APITest(
                "db_admin",
                "delete",
                "/api/users/1/",
                None,
                400,
                expected_data,
                no_second_user=True,
            )
        )

        expected_data = "{'message': \"You are not allowed to change other users' passwords\"}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                "/api/users/1/change_password/",
                {
                    "current_password": "current",
                    "new_password_1": "new",
                    "new_password_2": "new",
                },
                403,
                expected_data,
                no_second_user=True,
            )
        )

        expected_data = "{'message': 'Current password is incorrect'}"
        self._test_api(
            APITest(
                "db_admin",
                "patch",
                "/api/users/1/change_password/",
                {
                    "current_password": "current",
                    "new_password_1": "new",
                    "new_password_2": "new",
                },
                400,
                expected_data,
                no_second_user=True,
            )
        )

        expected_data = "{'id': 2, 'username': 'db_internal_write', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_write', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:24:53+01:00', 'has_password': False, 'has_authorization_groups': True, 'has_product_group_members': False, 'has_product_members': True, 'has_api_tokens': False, 'has_instance_permissions': False, 'has_product_notifications': False, 'notification_email_active': True, 'notification_ms_teams_active': False, 'notification_slack_active': False, 'notification_ms_teams_webhook': '', 'notification_slack_webhook': ''}"
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/users/me/",
                None,
                200,
                expected_data,
                no_second_user=True,
            )
        )

        post_data = {
            "setting_theme": "dark",
            "setting_list_size": "small",
            "setting_package_info_preference": "ecosyste.ms",
        }
        expected_data = "{'id': 2, 'username': 'db_internal_write', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_write', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'dark', 'setting_list_size': 'small', 'setting_package_info_preference': 'ecosyste.ms', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:24:53+01:00', 'has_password': False, 'has_authorization_groups': True, 'has_product_group_members': False, 'has_product_members': True, 'has_api_tokens': False, 'has_instance_permissions': False, 'has_product_notifications': False, 'notification_email_active': True, 'notification_ms_teams_active': False, 'notification_slack_active': False, 'notification_ms_teams_webhook': '', 'notification_slack_webhook': ''}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                "/api/users/my_settings/",
                post_data,
                200,
                expected_data,
                no_second_user=True,
            )
        )

        post_data = {"setting_theme": "medium"}
        expected_data = "{'message': 'Setting theme: \"medium\" is not a valid choice.'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                "/api/users/my_settings/",
                post_data,
                400,
                expected_data,
            )
        )

        post_data = {
            "notification_ms_teams_webhook": "https://example.com/ms_teams",
            "notification_slack_webhook": "https://example.com/slack",
        }
        expected_data = "{'id': 2, 'username': 'db_internal_write', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_write', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'dark', 'setting_list_size': 'small', 'setting_package_info_preference': 'ecosyste.ms', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:24:53+01:00', 'has_password': False, 'has_authorization_groups': True, 'has_product_group_members': False, 'has_product_members': True, 'has_api_tokens': False, 'has_instance_permissions': False, 'has_product_notifications': False, 'notification_email_active': True, 'notification_ms_teams_active': False, 'notification_slack_active': False, 'notification_ms_teams_webhook': 'https://example.com/ms_teams', 'notification_slack_webhook': 'https://example.com/slack'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                "/api/users/my_settings/",
                post_data,
                200,
                expected_data,
                no_second_user=True,
            )
        )

        # Not even a superuser gets to see the webhooks of another user
        expected_data = "{'id': 2, 'username': 'db_internal_write', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_write', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'dark', 'setting_list_size': 'small', 'setting_package_info_preference': 'ecosyste.ms', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:24:53+01:00', 'has_password': False, 'has_authorization_groups': True, 'has_product_group_members': False, 'has_product_members': True, 'has_api_tokens': False, 'has_instance_permissions': False, 'has_product_notifications': False, 'notification_email_active': True, 'notification_ms_teams_active': False, 'notification_slack_active': False}"
        self._test_api(
            APITest(
                "db_admin",
                "get",
                "/api/users/2/",
                None,
                200,
                expected_data,
                no_second_user=True,
            )
        )

        # The email address and the channels can be set in the same request as the webhooks
        post_data = {
            "email": "db_internal_write@example.com",
            "notification_email_active": True,
            "notification_ms_teams_active": True,
            "notification_slack_active": True,
        }
        expected_data = "{'id': 2, 'username': 'db_internal_write', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_write', 'email': 'db_internal_write@example.com', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'dark', 'setting_list_size': 'small', 'setting_package_info_preference': 'ecosyste.ms', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:24:53+01:00', 'has_password': False, 'has_authorization_groups': True, 'has_product_group_members': False, 'has_product_members': True, 'has_api_tokens': False, 'has_instance_permissions': False, 'has_product_notifications': False, 'notification_email_active': True, 'notification_ms_teams_active': True, 'notification_slack_active': True, 'notification_ms_teams_webhook': 'https://example.com/ms_teams', 'notification_slack_webhook': 'https://example.com/slack'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                "/api/users/my_settings/",
                post_data,
                200,
                expected_data,
                no_second_user=True,
            )
        )

        # A channel cannot be activated without its webhook
        post_data = {
            "notification_slack_webhook": "",
            "notification_slack_active": True,
        }
        expected_data = "{'message': 'Notification slack active: Cannot be activated without a webhook'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                "/api/users/my_settings/",
                post_data,
                400,
                expected_data,
                no_second_user=True,
            )
        )

        # Empty webhooks must be saved, otherwise they could not be cleared
        post_data = {
            "notification_email_active": False,
            "notification_ms_teams_active": False,
            "notification_slack_active": False,
            "notification_ms_teams_webhook": "",
            "notification_slack_webhook": "",
        }
        expected_data = "{'id': 2, 'username': 'db_internal_write', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_write', 'email': 'db_internal_write@example.com', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'dark', 'setting_list_size': 'small', 'setting_package_info_preference': 'ecosyste.ms', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:24:53+01:00', 'has_password': False, 'has_authorization_groups': True, 'has_product_group_members': False, 'has_product_members': True, 'has_api_tokens': False, 'has_instance_permissions': False, 'has_product_notifications': False, 'notification_email_active': False, 'notification_ms_teams_active': False, 'notification_slack_active': False, 'notification_ms_teams_webhook': '', 'notification_slack_webhook': ''}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                "/api/users/my_settings/",
                post_data,
                200,
                expected_data,
                no_second_user=True,
            )
        )

    @patch("application.access_control.services.api_token_authentication.APITokenAuthentication.authenticate")
    def test_users_filter_has_instance_permissions(self, mock_authentication):
        Instance_Permission.objects.create(
            user=User.objects.get(username="db_internal_read"),
            area=Instance_Areas.VEX,
            role=Instance_Roles.Reader,
        )
        mock_authentication.return_value = User.objects.get(username="db_admin"), None

        response = APIClient().get("/api/users/?has_instance_permissions=true")
        self.assertEqual(200, response.status_code)
        self.assertEqual(
            [("db_internal_read", True)],
            [(user["username"], user["has_instance_permissions"]) for user in response.data["results"]],
        )

        response = APIClient().get("/api/users/?has_instance_permissions=false&ordering=-has_instance_permissions")
        self.assertEqual(200, response.status_code)
        self.assertNotIn("db_internal_read", [user["username"] for user in response.data["results"]])

    def test_authorization_user_names(self):
        expected_data = "{'count': 5, 'next': None, 'previous': None, 'results': [{'id': 1, 'username': 'db_admin', 'full_name': 'db_admin'}, {'id': 2, 'username': 'db_internal_write', 'full_name': 'db_internal_write'}, {'id': 3, 'username': 'db_internal_read', 'full_name': 'db_internal_read'}, {'id': 4, 'username': 'db_external', 'full_name': 'db_external'}, {'id': 6, 'username': 'db_product_group_user', 'full_name': 'db_product_group_user'}]}"
        self._test_api(APITest("db_admin", "get", "/api/user_names/", None, 200, expected_data))

        expected_data = "{'count': 2, 'next': None, 'previous': None, 'results': [{'id': 3, 'username': 'db_internal_read', 'full_name': 'db_internal_read'}, {'id': 4, 'username': 'db_external', 'full_name': 'db_external'}]}"
        self._test_api(APITest("db_external", "get", "/api/user_names/", None, 200, expected_data))

        expected_data = "{'id': 3, 'username': 'db_internal_read', 'full_name': 'db_internal_read'}"
        self._test_api(APITest("db_external", "get", "/api/user_names/3/", None, 200, expected_data))

        expected_data = "{'message': 'No User matches the given query.'}"
        self._test_api(APITest("db_external", "get", "/api/user_names/2/", None, 404, expected_data))
