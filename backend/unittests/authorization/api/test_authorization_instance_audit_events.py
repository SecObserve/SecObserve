from datetime import datetime, timezone

from application.audit_trail.models import Instance_Audit_Event
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)

URL = "/api/instance_audit_events/"

EVENT_1 = "{'id': 1, 'created': '2026-01-01T01:00:00+01:00', 'user_full_name': '', 'object_type': 'User', 'object_id': 1, 'object_name': 'db_user', 'action': 'Created', 'changes': None, 'user': None}"


class TestAuthorizationInstanceAuditEvents(TestAuthorizationBase):
    def test_authorization_instance_audit_events(self):
        Instance_Audit_Event.objects.all().delete()
        Instance_Audit_Event.objects.create(
            id=1,
            created=datetime(2026, 1, 1, tzinfo=timezone.utc),
            object_type="User",
            object_id=1,
            object_name="db_user",
            action="Created",
        )

        expected_data = f"{{'count': 1, 'next': None, 'previous': None, 'results': [{EVENT_1}]}}"
        self._test_api(APITest("db_admin", "get", URL, None, 200, expected_data))
        self._test_api(APITest("db_admin", "post", URL, {}, 405, None))

        self._test_api(APITest("db_internal_write", "get", URL, None, 403, None))
        self._test_api(APITest("db_external", "get", URL, None, 403, None))
