from application.access_control.models import Instance_Permission, User
from application.authorization.services.roles_permissions import (
    Instance_Areas,
    Instance_Roles,
)
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)


class TestAuthorizationPeriodicTasks(TestAuthorizationBase):

    def test_authorization_periodic_tasks(self):
        expected_data = "{'count': 2, 'next': None, 'previous': None, 'results': [{'id': 1, 'task': 'Calculate product metrics', 'start_time': '2022-12-15T17:10:35.513000+01:00', 'duration': 1234, 'status': 'Success', 'message': 'Task completed successfully'}, {'id': 2, 'task': 'Calculate product metrics', 'start_time': '2022-12-16T17:10:35.513000+01:00', 'duration': 5678, 'status': 'Failure', 'message': 'Exception has occurred'}]}"
        self._test_api(APITest("db_admin", "get", "/api/periodic_tasks/", None, 200, expected_data))

        expected_data = "{'id': 1, 'task': 'Calculate product metrics', 'start_time': '2022-12-15T17:10:35.513000+01:00', 'duration': 1234, 'status': 'Success', 'message': 'Task completed successfully'}"
        self._test_api(APITest("db_admin", "get", "/api/periodic_tasks/1/", None, 200, expected_data))

        self._test_api(APITest("db_internal_write", "get", "/api/periodic_tasks/", None, 403, None))

        self._test_api(APITest("db_internal_write", "get", "/api/periodic_tasks/1/", None, 403, None))

        expected_data = "{'tasks': ['Calculate product metrics', 'Expire risk acceptances', 'Housekeeping', 'Import EPSS and cvss-bt', 'Import SPDX licenses', 'Import observations from API configurations, OSV and VulnerableCode', 'Scan products with changed OSV vulnerabilities']}"
        self._test_api(APITest("db_admin", "get", "/api/periodic_tasks/registered_tasks/", None, 200, expected_data))

        self._test_api(APITest("db_internal_write", "get", "/api/periodic_tasks/registered_tasks/", None, 403, None))

        post_data = {"task": "Unknown task"}
        self._test_api(APITest("db_admin", "post", "/api/periodic_tasks/run/", post_data, 400, None))

        self._test_api(APITest("db_internal_write", "post", "/api/periodic_tasks/run/", post_data, 403, None))

    def test_authorization_periodic_tasks_instance_permission(self):
        # An unknown task is rejected with 400 after the permission check, so nothing is run
        post_data = {"task": "Unknown task"}

        def check(expected_read: int, expected_run: int) -> None:
            self._test_api(APITest("db_internal_read", "get", "/api/periodic_tasks/1/", None, expected_read, None))
            self._test_api(
                APITest("db_internal_read", "get", "/api/periodic_tasks/registered_tasks/", None, expected_read, None)
            )
            self._test_api(
                APITest("db_internal_read", "post", "/api/periodic_tasks/run/", post_data, expected_run, None)
            )

        check(403, 403)

        instance_permission = Instance_Permission.objects.create(
            user=User.objects.get(username="db_internal_read"),
            area=Instance_Areas.Background_Tasks,
            role=Instance_Roles.Reader,
        )
        check(200, 403)

        instance_permission.role = Instance_Roles.Maintainer
        instance_permission.save()
        check(200, 400)
