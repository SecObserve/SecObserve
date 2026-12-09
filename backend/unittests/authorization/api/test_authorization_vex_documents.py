from datetime import datetime, timezone

from application.access_control.models import Instance_Permission, User
from application.authorization.services.roles_permissions import (
    Instance_Areas,
    Instance_Roles,
)
from application.vex.models import VEX_Document, VEX_Statement
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)

NO_PERMISSION = "{'message': 'You do not have permission to perform this action.'}"


class TestAuthorizationVEXDocuments(TestAuthorizationBase):
    def test_authorization_vex_documents(self):
        now = datetime.now(timezone.utc)
        document = VEX_Document.objects.create(
            type="OpenVEX",
            document_id="document",
            version="1",
            current_release_date=now,
            initial_release_date=now,
            author="author",
        )
        statement = VEX_Statement.objects.create(document=document, vulnerability_id="CVE-2024-0001", status="fixed")
        document_url = f"/api/vex/vex_documents/{document.pk}/"
        statement_url = f"/api/vex/vex_statements/{statement.pk}/"
        import_url = "/api/vex/vex_import/"

        def check(expected_read: int, expected_maintain: int) -> None:
            self._test_api(APITest("db_internal_read", "get", document_url, None, expected_read, None))
            self._test_api(APITest("db_internal_read", "head", document_url, None, expected_read, None))
            self._test_api(APITest("db_internal_read", "get", statement_url, None, expected_read, None))
            # The JSON body is rejected as unsupported media type, but only after the permission check
            self._test_api(APITest("db_internal_read", "post", import_url, {}, expected_maintain, None))

        self._test_api(APITest("db_admin", "get", document_url, None, 200, None))
        self._test_api(APITest("db_admin", "head", document_url, None, 200, None))
        check(403, 403)

        instance_permission = Instance_Permission.objects.create(
            user=User.objects.get(username="db_internal_read"), area=Instance_Areas.VEX, role=Instance_Roles.Reader
        )
        check(200, 403)
        self._test_api(APITest("db_internal_read", "delete", document_url, None, 403, NO_PERMISSION))

        instance_permission.role = Instance_Roles.Maintainer
        instance_permission.save()
        check(200, 415)
        self._test_api(APITest("db_internal_read", "delete", document_url, None, 204, None))

        self._test_api(
            APITest(
                "db_internal_write", "get", "/api/vex/vex_documents/", None, 403, NO_PERMISSION, no_second_user=True
            )
        )
