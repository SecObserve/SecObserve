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


class TestAuthorizationGeneralRules(TestAuthorizationBase):
    def test_authorization_general_rules(self):
        # --- general_rules ---

        expected_data = "{'count': 1, 'next': None, 'previous': None, 'results': [{'id': 3, 'user': None, 'approval_status': '', 'rejection_remark': '', 'approval_date': None, 'approval_user': None, 'user_full_name': None, 'approval_user_full_name': None, 'name': 'db_general_rule', 'description': '', 'type': 'Fields', 'scanner_prefix': '', 'title': '', 'description_observation': '', 'origin_component_name_version': '', 'origin_component_purl': '', 'origin_docker_image_name_tag': '', 'origin_endpoint_url': '', 'origin_service_name': '', 'origin_source_file': '', 'origin_cloud_qualified_resource': '', 'origin_kubernetes_qualified_resource': '', 'new_severity': '', 'new_status': '', 'new_vex_justification': '', 'new_vex_remediations': None, 'rego_module': '', 'enabled': True, 'parser': 1}]}"
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/general_rules/",
                None,
                200,
                expected_data,
            )
        )

        expected_data = "{'message': 'No Rule matches the given query.'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/general_rules/1/",
                None,
                404,
                expected_data,
            )
        )

        expected_data = "{'id': 3, 'user': None, 'approval_status': '', 'rejection_remark': '', 'approval_date': None, 'approval_user': None, 'user_full_name': None, 'approval_user_full_name': None, 'name': 'db_general_rule', 'description': '', 'type': 'Fields', 'scanner_prefix': '', 'title': '', 'description_observation': '', 'origin_component_name_version': '', 'origin_component_purl': '', 'origin_docker_image_name_tag': '', 'origin_endpoint_url': '', 'origin_service_name': '', 'origin_source_file': '', 'origin_cloud_qualified_resource': '', 'origin_kubernetes_qualified_resource': '', 'new_severity': '', 'new_status': '', 'new_vex_justification': '', 'new_vex_remediations': None, 'rego_module': '', 'enabled': True, 'parser': 1}"
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/general_rules/3/",
                None,
                200,
                expected_data,
            )
        )

        post_data = {"name": "string", "parser": 1}
        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "post",
                "/api/general_rules/",
                post_data,
                403,
                expected_data,
            )
        )

        expected_data = "{'id': 4, 'user': 'db_admin', 'approval_status': 'Auto approved', 'rejection_remark': '', 'approval_date': None, 'approval_user': None, 'user_full_name': 'db_admin', 'approval_user_full_name': None, 'name': 'string', 'description': '', 'type': 'Fields', 'scanner_prefix': '', 'title': '', 'description_observation': '', 'origin_component_name_version': '', 'origin_component_purl': '', 'origin_docker_image_name_tag': '', 'origin_endpoint_url': '', 'origin_service_name': '', 'origin_source_file': '', 'origin_cloud_qualified_resource': '', 'origin_kubernetes_qualified_resource': '', 'new_severity': '', 'new_status': '', 'new_vex_justification': '', 'new_vex_remediations': None, 'rego_module': '', 'enabled': True, 'parser': 1}"
        self._test_api(APITest("db_admin", "post", "/api/general_rules/", post_data, 201, expected_data))

        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                "/api/general_rules/3/",
                {"name": "changed"},
                403,
                expected_data,
            )
        )

        expected_data = "{'id': 3, 'user': 'db_admin', 'approval_status': 'Auto approved', 'rejection_remark': '', 'approval_date': None, 'approval_user': None, 'user_full_name': 'db_admin', 'approval_user_full_name': None, 'name': 'changed', 'description': '', 'type': 'Fields', 'scanner_prefix': 'also_changed', 'title': '', 'description_observation': '', 'origin_component_name_version': '', 'origin_component_purl': '', 'origin_docker_image_name_tag': '', 'origin_endpoint_url': '', 'origin_service_name': '', 'origin_source_file': '', 'origin_cloud_qualified_resource': '', 'origin_kubernetes_qualified_resource': '', 'new_severity': '', 'new_status': '', 'new_vex_justification': '', 'new_vex_remediations': None, 'rego_module': '', 'enabled': True, 'parser': 1}"
        self._test_api(
            APITest(
                "db_admin",
                "patch",
                "/api/general_rules/3/",
                {"name": "changed", "scanner_prefix": "also_changed"},
                200,
                expected_data,
            )
        )

        expected_data = "{'results': []}"
        self._test_api(APITest("db_admin", "post", "/api/general_rules/3/simulate/", None, 200, expected_data))

        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(APITest("db_internal_write", "post", "/api/general_rules/3/simulate/", None, 403, expected_data))

        expected_data = "None"
        self._test_api(APITest("db_admin", "post", "/api/general_rules/3/evaluate/", None, 202, expected_data))

        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(APITest("db_internal_write", "post", "/api/general_rules/3/evaluate/", None, 403, expected_data))

        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "delete",
                "/api/general_rules/3/",
                None,
                403,
                expected_data,
            )
        )

        expected_data = "None"
        self._test_api(APITest("db_admin", "delete", "/api/general_rules/3/", None, 204, expected_data))

    def test_authorization_general_rules_instance_permission(self):
        post_data = {"name": "string", "parser": 1}
        self._test_api(APITest("db_internal_read", "post", "/api/general_rules/", post_data, 403, NO_PERMISSION))
        self._test_api(APITest("db_internal_read", "patch", "/api/general_rules/3/", {"name": "x"}, 403, NO_PERMISSION))
        self._test_api(APITest("db_internal_read", "post", "/api/general_rules/3/simulate/", None, 403, NO_PERMISSION))

        Instance_Permission.objects.create(
            user=User.objects.get(username="db_internal_read"),
            area=Instance_Areas.General_Rules,
            role=Instance_Roles.Maintainer,
        )

        self._test_api(APITest("db_internal_read", "post", "/api/general_rules/", post_data, 201, None))
        self._test_api(APITest("db_internal_read", "patch", "/api/general_rules/3/", {"name": "x"}, 200, None))
        self._test_api(APITest("db_internal_read", "post", "/api/general_rules/3/simulate/", None, 200, None))
        self._test_api(APITest("db_internal_read", "post", "/api/general_rules/3/evaluate/", None, 202, None))
        self._test_api(
            APITest(
                "db_internal_read",
                "patch",
                "/api/general_rules/3/approval/",
                {"approval_status": "Approved"},
                400,
                None,
            )
        )
        self._test_api(APITest("db_internal_write", "post", "/api/general_rules/", post_data, 403, NO_PERMISSION))
        self._test_api(APITest("db_internal_read", "delete", "/api/general_rules/3/", None, 204, None))
