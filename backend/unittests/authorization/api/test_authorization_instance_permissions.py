from application.access_control.models import (
    Authorization_Group,
    Instance_Permission,
    User,
)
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
        post_data = {"user": 2, "area": Instance_Areas.VEX, "role": Instance_Roles.Maintainer}

        # Users see only their own instance permissions
        expected_data = "{'count': 1, 'next': None, 'previous': None, 'results': [{'id': 1, 'area': 30, 'role': 1, 'user': 3, 'authorization_group': None}]}"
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
                "{'message': 'Non field errors: User, authorization group and area cannot be changed'}",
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

    def test_authorization_instance_permissions_authorization_group(self):
        instance_permission = Instance_Permission.objects.create(
            authorization_group=Authorization_Group.objects.get(name="non_oidc_group"),
            area=Instance_Areas.Background_Tasks,
            role=Instance_Roles.Reader,
        )
        detail_url = f"{URL}{instance_permission.pk}/"

        # Members see the instance permissions of their authorization groups, others don't
        expected_data = f"{{'count': 1, 'next': None, 'previous': None, 'results': [{{'id': {instance_permission.pk}, 'area': 10, 'role': 1, 'user': None, 'authorization_group': 3}}]}}"
        self._test_api(APITest("db_internal_read", "get", URL, None, 200, expected_data))
        self._test_api(APITest("db_product_group_user", "get", detail_url, None, 404, None))
        self._test_api(APITest("db_internal_read", "get", "/api/periodic_tasks/", None, 200, None))
        self._test_api(APITest("db_product_group_user", "get", "/api/periodic_tasks/", None, 403, NO_PERMISSION))

        # External members neither get nor see the instance permissions of their authorization groups
        instance_permission.authorization_group.users.add(User.objects.get(username="db_external"))
        group_url = f"/api/authorization_groups/{instance_permission.authorization_group.pk}/"
        expected_group = "{{'id': 3, 'has_product_group_members': False, 'has_product_members': False, 'has_users': True, 'has_instance_permissions': {}, 'is_manager': False, 'name': 'non_oidc_group', 'oidc_group': ''}}"
        self._test_api(APITest("db_internal_read", "get", group_url, None, 200, expected_group.format(True)))
        self._test_api(APITest("db_external", "get", group_url, None, 200, expected_group.format(False)))
        self._test_api(
            APITest("db_external", "get", URL, None, 200, "{'count': 0, 'next': None, 'previous': None, 'results': []}")
        )

        # db_internal_write manages the group, but must not hand out its instance permissions
        self._test_api(
            APITest(
                "db_internal_write",
                "post",
                "/api/authorization_group_members/",
                {"authorization_group": 3, "user": 6, "is_manager": False},
                403,
                NO_PERMISSION,
            )
        )
        self._test_api(APITest("db_internal_write", "delete", group_url, None, 403, NO_PERMISSION))

        self._test_api(
            APITest(
                "db_internal_read", "post", URL, {"authorization_group": 1, "area": 10, "role": 1}, 403, NO_PERMISSION
            )
        )

        self._test_api(
            APITest(
                "db_admin",
                "post",
                URL,
                {"authorization_group": 1, "area": Instance_Areas.VEX, "role": Instance_Roles.Maintainer},
                201,
                None,
            )
        )
        self._test_api(
            APITest(
                "db_admin",
                "post",
                URL,
                {"authorization_group": 3, "area": Instance_Areas.Background_Tasks, "role": Instance_Roles.Maintainer},
                400,
                "{'message': 'Non field errors: The fields authorization_group, area must make a unique set.'}",
            )
        )
        for post_data in (
            {"area": Instance_Areas.VEX, "role": Instance_Roles.Reader},
            {"user": 2, "authorization_group": 2, "area": Instance_Areas.VEX, "role": Instance_Roles.Reader},
        ):
            self._test_api(
                APITest(
                    "db_admin",
                    "post",
                    URL,
                    post_data,
                    400,
                    "{'message': 'Non field errors: Either user or authorization group must be set'}",
                )
            )
        self._test_api(
            APITest(
                "db_admin",
                "patch",
                detail_url,
                {"authorization_group": 1},
                400,
                "{'message': 'Non field errors: User, authorization group and area cannot be changed'}",
            )
        )
        self._test_api(APITest("db_admin", "patch", detail_url, {"role": Instance_Roles.Maintainer}, 200, None))
        self._test_api(APITest("db_admin", "delete", detail_url, None, 204, None))
