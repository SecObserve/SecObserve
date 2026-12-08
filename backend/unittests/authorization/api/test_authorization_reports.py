from application.access_control.models import User
from application.reports.models import Report
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)

NO_REPORT = "{'message': 'No Report matches the given query.'}"


def _report(username: str) -> Report:
    return Report.objects.create(
        user=User.objects.get(username=username), name=f"report {username}", entity="observations", format="CSV"
    )


class TestAuthorizationReports(TestAuthorizationBase):
    def test_authorization_reports(self):
        # Reports are private to their owner, independent of roles and superuser status
        admin_report = _report("db_admin")
        write_report = _report("db_internal_write")

        reports = "/api/reports/"
        own = f"{reports}{write_report.pk}/"

        # List
        self._test_api(APITest("db_admin", "get", reports, None, 200, None))
        self._test_api(APITest("db_internal_write", "get", reports, None, 200, None, no_second_user=True))
        expected_data = "{'count': 0, 'next': None, 'previous': None, 'results': []}"
        self._test_api(APITest("db_internal_read", "get", reports, None, 200, expected_data))

        # Read
        self._test_api(APITest("db_internal_write", "get", own, None, 200, None, no_second_user=True))
        self._test_api(APITest("db_internal_write", "get", f"{reports}{admin_report.pk}/", None, 404, NO_REPORT))
        self._test_api(APITest("db_admin", "get", own, None, 404, NO_REPORT))

        # Run
        self._test_api(APITest("db_internal_write", "get", f"{own}run/", None, 200, None, no_second_user=True))
        self._test_api(APITest("db_internal_read", "get", f"{own}run/", None, 404, NO_REPORT))

        # Create
        post_data = {"name": "new", "entity": "observations", "format": "CSV"}
        self._test_api(APITest("db_external", "post", reports, post_data, 201, None))

        # Update
        self._test_api(APITest("db_internal_read", "patch", own, {"name": "renamed"}, 404, NO_REPORT))
        self._test_api(APITest("db_internal_write", "patch", own, {"name": "renamed"}, 200, None, no_second_user=True))

        # Delete
        self._test_api(APITest("db_internal_read", "delete", own, None, 404, NO_REPORT))
        self._test_api(APITest("db_internal_write", "delete", own, None, 204, None))
