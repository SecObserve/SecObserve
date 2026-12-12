from datetime import datetime, timezone

from application.audit_trail.models import Instance_Audit_Event, Product_Audit_Event
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)

URL = "/api/audit_events/"

PRODUCT_EVENT = "{'id': 'product-1', 'scope': 'product', 'created': '2026-01-01T01:00:00+01:00', 'user': None, 'user_full_name': '', 'object_type': 'Product', 'object_id': 1, 'object_name': 'db_product_internal', 'action': 'Created', 'changes': None, 'product': 1, 'product_name': 'db_product_internal', 'is_product_group': False}"
INSTANCE_EVENT = "{'id': 'instance-1', 'scope': 'instance', 'created': '2026-01-02T01:00:00+01:00', 'user': None, 'user_full_name': '', 'object_type': 'User', 'object_id': 1, 'object_name': 'db_user', 'action': 'Created', 'changes': None, 'product': None, 'product_name': '', 'is_product_group': False}"


def _list(*events: str) -> str:
    return f"{{'count': {len(events)}, 'next': None, 'previous': None, 'results': [{', '.join(events)}]}}"


class TestAuthorizationAuditEvents(TestAuthorizationBase):
    def test_authorization_audit_events(self):
        Product_Audit_Event.objects.all().delete()
        Instance_Audit_Event.objects.all().delete()
        Product_Audit_Event.objects.create(
            id=1,
            product_id=1,
            product_name="db_product_internal",
            created=datetime(2026, 1, 1, tzinfo=timezone.utc),
            object_type="Product",
            object_id=1,
            object_name="db_product_internal",
            action="Created",
        )
        Instance_Audit_Event.objects.create(
            id=1,
            created=datetime(2026, 1, 2, tzinfo=timezone.utc),
            object_type="User",
            object_id=1,
            object_name="db_user",
            action="Created",
        )

        self._test_api(APITest("db_admin", "get", URL, None, 200, _list(INSTANCE_EVENT, PRODUCT_EVENT)))
        self._test_api(APITest("db_admin", "get", f"{URL}?scope=all", None, 200, _list(INSTANCE_EVENT, PRODUCT_EVENT)))
        self._test_api(
            APITest("db_admin", "get", f"{URL}?ordering=created", None, 200, _list(PRODUCT_EVENT, INSTANCE_EVENT))
        )
        self._test_api(APITest("db_admin", "get", f"{URL}?scope=product", None, 200, _list(PRODUCT_EVENT)))
        self._test_api(APITest("db_admin", "get", f"{URL}?scope=instance", None, 200, _list(INSTANCE_EVENT)))
        self._test_api(APITest("db_admin", "get", f"{URL}?product=1", None, 200, _list(PRODUCT_EVENT)))
        self._test_api(APITest("db_admin", "get", f"{URL}?scope=instance&product=1", None, 200, _list(INSTANCE_EVENT)))
        self._test_api(APITest("db_admin", "get", f"{URL}?search=db_user", None, 200, _list(INSTANCE_EVENT)))
        self._test_api(APITest("db_admin", "get", f"{URL}?object_type=Product", None, 200, _list(PRODUCT_EVENT)))
        self._test_api(APITest("db_admin", "get", f"{URL}?created_after=invalid", None, 400, None))
        self._test_api(APITest("db_admin", "get", f"{URL}?scope=instance&user=99999", None, 400, None))
        self._test_api(APITest("db_admin", "post", URL, {}, 405, None))

        self._test_api(APITest("db_internal_write", "get", URL, None, 403, None))
        self._test_api(APITest("db_external", "get", URL, None, 403, None))
