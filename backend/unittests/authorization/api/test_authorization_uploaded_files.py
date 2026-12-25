from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import patch

from botocore.exceptions import ClientError, EndpointConnectionError
from django.test import override_settings
from rest_framework.test import APIClient

from application.access_control.models import User
from application.audit_trail.models import Instance_Audit_Event, Product_Audit_Event
from application.commons.models import Settings
from application.import_observations.models import Uploaded_File
from application.import_observations.types import Storage_State
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)
from unittests.authorization.services.test_authorization import (
    prepare_authorization_groups,
)

URL = "/api/uploaded_files/"
CONTENT = b"content"

FILE_1 = "{'id': 1, 'created': '2026-01-01T01:00:00+01:00', 'user_full_name': '', 'product_name': 'db_product_internal', 'branch_name': '', 'service_name': '', 'filename': 'report.json', 'scanner': '', 'size': 7, 'sha256': 'hash', 'storage_state': 'Stored', 'storage_error': 'http://s3/bucket/key', 'user': None, 'product': 1}"
FILE_1_MAINTAINER = "{'id': 1, 'created': '2026-01-01T01:00:00+01:00', 'user_full_name': '', 'product_name': 'db_product_internal', 'branch_name': '', 'service_name': '', 'filename': 'report.json', 'scanner': '', 'size': 7, 'sha256': 'hash', 'storage_state': 'Stored', 'user': None, 'product': 1}"
FILE_2 = "{'id': 2, 'created': '2026-01-02T01:00:00+01:00', 'user_full_name': '', 'product_name': 'db_product_external', 'branch_name': '', 'service_name': '', 'filename': 'report.json', 'scanner': '', 'size': 7, 'sha256': 'hash', 'storage_state': 'Stored', 'storage_error': 'http://s3/bucket/key', 'user': None, 'product': 2}"
FILE_2_MAINTAINER = "{'id': 2, 'created': '2026-01-02T01:00:00+01:00', 'user_full_name': '', 'product_name': 'db_product_external', 'branch_name': '', 'service_name': '', 'filename': 'report.json', 'scanner': '', 'size': 7, 'sha256': 'hash', 'storage_state': 'Stored', 'user': None, 'product': 2}"
FILE_99 = "{'id': 3, 'created': '2026-01-03T01:00:00+01:00', 'user_full_name': '', 'product_name': 'db_product_deleted', 'branch_name': '', 'service_name': '', 'filename': 'report.json', 'scanner': '', 'size': 7, 'sha256': 'hash', 'storage_state': 'Stored', 'storage_error': 'http://s3/bucket/key', 'user': None, 'product': 99}"


def _list(*files: str) -> str:
    return f"{{'count': {len(files)}, 'next': None, 'previous': None, 'results': [{', '.join(files)}]}}"


@override_settings(UPLOADED_FILES_S3_BUCKET="bucket")
class TestAuthorizationUploadedFiles(TestAuthorizationBase):
    def setUp(self):
        super().setUp()
        for file_id, (product_id, product_name) in enumerate(
            ((1, "db_product_internal"), (2, "db_product_external"), (99, "db_product_deleted")), start=1
        ):
            Uploaded_File.objects.create(
                id=file_id,
                created=datetime(2026, 1, file_id, tzinfo=timezone.utc),
                product_id=product_id,
                product_name=product_name,
                filename="report.json",
                size=len(CONTENT),
                sha256="hash",
                object_key=f"{product_id}/key",
                bucket="old-bucket",
                storage_state=Storage_State.STORAGE_STATE_STORED,
                storage_error="http://s3/bucket/key",
            )

        patcher = patch("application.import_observations.services.uploaded_file._get_client")
        self.get_object = patcher.start().return_value.get_object
        self.addCleanup(patcher.stop)
        self.get_object.side_effect = lambda **_: {"Body": BytesIO(CONTENT)}

    def _download(self, username, pk):
        user = User.objects.get(username=username)
        with (
            patch(
                "application.access_control.services.api_token_authentication.APITokenAuthentication.authenticate",
                return_value=(user, None),
            ),
            patch("application.audit_trail.services.audit_trail.get_current_user", return_value=user),
        ):
            return APIClient().get(f"{URL}{pk}/download/")

    def test_authorization_uploaded_files_product_member(self):
        self._test_authorization_uploaded_files()

    def test_authorization_uploaded_files_product_authorization_group_member(self):
        prepare_authorization_groups()
        self._test_authorization_uploaded_files()

    def _test_authorization_uploaded_files(self):
        self._test_api(APITest("db_admin", "get", URL, None, 200, _list(FILE_99, FILE_2, FILE_1)))
        self._test_api(APITest("db_admin", "get", f"{URL}?product=99", None, 200, _list(FILE_99)))
        self._test_api(APITest("db_admin", "post", URL, {}, 405, None))

        self._test_api(APITest("db_internal_write", "get", f"{URL}?product=1", None, 200, _list(FILE_1_MAINTAINER)))
        self._test_api(APITest("db_internal_write", "get", URL, None, 400, None))
        self._test_api(APITest("db_internal_write", "get", f"{URL}?product=²", None, 400, None))
        self._test_api(APITest("db_internal_write", "get", f"{URL}?product=2", None, 403, None))
        self._test_api(APITest("db_internal_write", "get", f"{URL}?product=99", None, 400, None))

        self._test_api(APITest("db_internal_read", "get", f"{URL}?product=1", None, 403, None))

        self._test_api(APITest("db_external", "get", f"{URL}?product=2", None, 200, _list(FILE_2_MAINTAINER)))

    def test_download(self):
        response = self._download("db_internal_write", 1)

        self.assertEqual(200, response.status_code)
        self.assertEqual(CONTENT, b"".join(response.streaming_content))
        self.assertEqual("application/octet-stream", response["Content-Type"])
        self.assertEqual('attachment; filename="report.json"', response["Content-Disposition"])
        self.assertEqual("7", response["Content-Length"])
        self.get_object.assert_called_once_with(Bucket="old-bucket", Key="1/key")

    def test_download_filename_header(self):
        Uploaded_File.objects.filter(pk=1).update(filename='a"b ü.json')

        response = self._download("db_internal_write", 1)

        self.assertEqual("attachment; filename*=utf-8''a%22b%20%C3%BC.json", response["Content-Disposition"])
        self.assertEqual("application/octet-stream", response["Content-Type"])

    def test_download_permissions(self):
        for username, pk, status_code in (
            ("db_internal_read", 1, 403),
            ("db_internal_write", 2, 404),
            ("db_internal_write", 3, 404),
        ):
            with self.subTest(username=username, pk=pk):
                self.assertEqual(status_code, self._download(username, pk).status_code)
        self.get_object.assert_not_called()

        self.assertEqual(200, self._download("db_admin", 3).status_code)

    def test_download_not_stored(self):
        for storage_state in (
            Storage_State.STORAGE_STATE_PENDING,
            Storage_State.STORAGE_STATE_LOCAL,
            Storage_State.STORAGE_STATE_FAILED,
        ):
            Uploaded_File.objects.filter(pk=1).update(storage_state=storage_state)
            self.assertEqual(404, self._download("db_internal_write", 1).status_code)
        self.get_object.assert_not_called()

    def test_download_missing_in_storage(self):
        self.get_object.side_effect = ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")

        self.assertEqual(404, self._download("db_internal_write", 1).status_code)

    def test_download_is_logged(self):
        Product_Audit_Event.objects.all().delete()

        self.assertEqual(200, self._download("db_internal_write", 1).status_code)

        event = Product_Audit_Event.objects.get()
        self.assertEqual(1, event.product_id)
        self.assertEqual("db_product_internal", event.product_name)
        self.assertEqual("Uploaded file", event.object_type)
        self.assertEqual(1, event.object_id)
        self.assertEqual("report.json", event.object_name)
        self.assertEqual("Downloaded", event.action)
        self.assertEqual("db_internal_write", event.user.username)
        self.assertIsNone(event.changes)

    def test_download_of_deleted_product_is_logged(self):
        Product_Audit_Event.objects.all().delete()
        Instance_Audit_Event.objects.all().delete()

        self.assertEqual(200, self._download("db_admin", 3).status_code)

        event = Product_Audit_Event.objects.get()
        self.assertEqual(99, event.product_id)
        self.assertEqual("db_product_deleted", event.product_name)
        self.assertFalse(Instance_Audit_Event.objects.exists())

    def test_refused_or_failed_download_is_not_logged(self):
        Product_Audit_Event.objects.all().delete()

        self.assertEqual(403, self._download("db_internal_read", 1).status_code)
        self.get_object.side_effect = ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        self.assertEqual(404, self._download("db_internal_write", 1).status_code)
        self.get_object.side_effect = EndpointConnectionError(endpoint_url="http://s3")
        self.assertEqual(500, self._download("db_internal_write", 1).status_code)
        for storage_state in (Storage_State.STORAGE_STATE_LOCAL, Storage_State.STORAGE_STATE_FAILED):
            Uploaded_File.objects.filter(pk=1).update(storage_state=storage_state)
            self.assertEqual(404, self._download("db_internal_write", 1).status_code)

        self.assertFalse(Product_Audit_Event.objects.exists())

    def test_download_is_not_logged_without_audit_trail(self):
        Product_Audit_Event.objects.all().delete()
        settings = Settings.load()
        settings.feature_audit_trail = False
        settings.save()

        self.assertEqual(200, self._download("db_internal_write", 1).status_code)

        self.assertFalse(Product_Audit_Event.objects.exists())
