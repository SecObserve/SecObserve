from application.access_control.models import Instance_Permission, User
from application.authorization.services.roles_permissions import (
    Instance_Areas,
    Instance_Roles,
)
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)

NO_PERMISSION = "{'message': 'You do not have permission to perform this action.'}"
URL = "/api/instance_permissions/"


class TestAuthorizationInstancePermissions(TestAuthorizationBase):
    def test_authorization_instance_permissions(self):
        instance_permission = Instance_Permission.objects.create(
            user=User.objects.get(username="db_internal_read"),
            area=Instance_Areas.VEX,
            role=Instance_Roles.Reader,
        )
        detail_url = f"{URL}{instance_permission.pk}/"
        post_data = {"user": 2, "area": Instance_Areas.Global_Webhooks, "role": Instance_Roles.Maintainer}

        # Users see only their own instance permissions
        expected_data = "{'count': 1, 'next': None, 'previous': None, 'results': [{'id': 1, 'user_data': {'id': 3, 'username': 'db_internal_read', 'first_name': '', 'last_name': '', 'full_name': 'db_internal_read', 'email': '', 'is_active': True, 'is_superuser': False, 'is_external': False, 'is_service_account': False, 'instance_role': None, 'setting_theme': 'light', 'setting_list_size': 'medium', 'setting_package_info_preference': 'open/source/insights', 'setting_metrics_timespan': 'Week', 'setting_rows_per_page': 25, 'setting_hidden_observation_columns': '', 'permissions': [<Permissions.Product_Create: 1104>, <Permissions.Product_Group_Create: 1004>, <Permissions.VEX_Document_View: 8101>], 'oidc_groups_hash': '', 'is_oidc_user': False, 'date_joined': '2022-12-07T20:25:06+01:00', 'has_password': False}, 'area': 2, 'role': 1, 'user': 3}]}"
        self._test_api(APITest("db_internal_read", "get", URL, None, 200, expected_data))
        self._test_api(APITest("db_internal_read", "get", detail_url, None, 200, None))
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                URL,
                None,
                200,
                "{'count': 0, 'next': None, 'previous': None, 'results': []}",
                no_second_user=True,
            )
        )
        self._test_api(APITest("db_internal_write", "get", detail_url, None, 404, None, no_second_user=True))

        # Even a user with an instance permission cannot manage instance permissions
        for username in ("db_internal_read", "db_internal_write"):
            self._test_api(APITest(username, "post", URL, post_data, 403, NO_PERMISSION))
            self._test_api(APITest(username, "patch", detail_url, {"role": 2}, 403, NO_PERMISSION, True))
            self._test_api(APITest(username, "delete", detail_url, None, 403, NO_PERMISSION))

        self._test_api(APITest("db_admin", "get", URL, None, 200, None))
        self._test_api(APITest("db_admin", "post", URL, post_data, 201, None))
        self._test_api(
            APITest(
                "db_admin",
                "post",
                URL,
                post_data,
                400,
                "{'message': 'Non field errors: The fields user, area must make a unique set.'}",
            )
        )
        self._test_api(
            APITest(
                "db_admin", "post", URL, post_data | {"area": 99}, 400, "{'message': 'Area: Area 99 does not exist'}"
            )
        )
        self._test_api(
            APITest(
                "db_admin",
                "post",
                URL,
                post_data | {"user": 4},
                400,
                "{'message': 'Non field errors: External users cannot have instance permissions'}",
            )
        )
        self._test_api(
            APITest(
                "db_admin",
                "patch",
                "/api/users/3/",
                {"is_external": True},
                400,
                "{'message': 'Is external: User has instance permissions, remove them before making the user external'}",
            )
        )
        self._test_api(
            APITest(
                "db_admin", "post", URL, post_data | {"role": 99}, 400, "{'message': 'Role: Role 99 does not exist'}"
            )
        )
        self._test_api(
            APITest(
                "db_admin",
                "patch",
                detail_url,
                {"area": Instance_Areas.General_Rules},
                400,
                "{'message': 'Non field errors: User and area cannot be changed'}",
            )
        )
        self._test_api(
            APITest(
                "db_admin",
                "post",
                URL,
                {"user": 2, "area": Instance_Areas.General_Rules, "role": Instance_Roles.Reader},
                400,
                "{'message': 'Non field errors: Role Reader is not available for General Rules'}",
            )
        )
        self._test_api(APITest("db_admin", "patch", detail_url, {"role": Instance_Roles.Maintainer}, 200, None))
        self._test_api(APITest("db_admin", "delete", detail_url, None, 204, None))
