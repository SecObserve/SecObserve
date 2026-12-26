import errno
import hashlib
import os
import stat
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import ANY, MagicMock, patch

from botocore.exceptions import ClientError, EndpointConnectionError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import override_settings
from django.utils import timezone

from application.access_control.models import User
from application.commons.models import Settings
from application.core.models import Branch, Product, Service
from application.import_observations.models import Uploaded_File
from application.import_observations.services.uploaded_file import (
    _get_client,
    archive_uploaded_file,
    delete_old_uploaded_files,
    resolve_interrupted_transfers,
    retry_uploaded_files,
)
from application.import_observations.types import Storage_State
from unittests.base_test_case import BaseTestCase

SERVICE = "application.import_observations.services.uploaded_file"
CONTENT = b'{"a": 1}'
SHA256 = hashlib.sha256(CONTENT).hexdigest()
OUTAGE = EndpointConnectionError(endpoint_url="http://s3")


def _client_error(code: str, status: int = 400) -> ClientError:
    return ClientError(
        {"Error": {"Code": code, "Message": code}, "ResponseMetadata": {"HTTPStatusCode": status}}, "Operation"
    )


@override_settings(
    S3_ENDPOINT_URL="http://s3:9000",
    S3_REGION="region-1",
    S3_ADDRESSING_STYLE="path",
)
@patch(f"{SERVICE}.boto3.session.Session")
class TestClient(BaseTestCase):
    def test_client_config(self, mock_session: MagicMock) -> None:
        _get_client.__wrapped__(False)

        mock_client = mock_session.return_value.client
        mock_client.assert_called_once_with("s3", endpoint_url="http://s3:9000", region_name="region-1", config=ANY)
        config = mock_client.call_args.kwargs["config"]
        self.assertEqual("when_required", config.request_checksum_calculation)
        self.assertEqual("when_required", config.response_checksum_validation)
        self.assertEqual(5, config.connect_timeout)
        self.assertEqual(20, config.read_timeout)
        self.assertEqual({"total_max_attempts": 2, "mode": "standard"}, config.retries)
        self.assertEqual({"addressing_style": "path"}, config.s3)

    def test_client_config_quick(self, mock_session: MagicMock) -> None:
        _get_client.__wrapped__(True)

        config = mock_session.return_value.client.call_args.kwargs["config"]
        self.assertEqual("when_required", config.request_checksum_calculation)
        self.assertEqual("when_required", config.response_checksum_validation)
        self.assertEqual(3, config.connect_timeout)
        self.assertEqual(10, config.read_timeout)
        self.assertEqual({"total_max_attempts": 1, "mode": "standard"}, config.retries)

    @override_settings(S3_ENDPOINT_URL="")
    def test_client_default_endpoint(self, mock_session: MagicMock) -> None:
        _get_client.__wrapped__(False)

        mock_session.return_value.client.assert_called_once_with(
            "s3", endpoint_url=None, region_name="region-1", config=ANY
        )


@override_settings(S3_BUCKET="bucket", UPLOADED_FILES_LOCAL_DIR="")
class UploadedFileTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        # The product has no DB constraint, it doesn't need to exist
        self.product = Product(id=4711, name="product")
        self.file = SimpleUploadedFile("report.json", CONTENT)
        self.file.read()  # detect_parser() has read the file to its end
        self._enable_archive(True)

        patcher = patch(f"{SERVICE}._get_client")
        self.mock_get_client = patcher.start()
        self.addCleanup(patcher.stop)
        self.put_object = self.mock_get_client.return_value.put_object
        self.delete_object = self.mock_get_client.return_value.delete_object

    def _enable_archive(self, enabled: bool) -> None:
        settings = Settings.load()
        settings.feature_uploaded_file_archive = enabled
        settings.save()

    def _use_local_dir(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.local_dir = Path(directory.name)
        local_dir_setting = override_settings(UPLOADED_FILES_LOCAL_DIR=directory.name)
        local_dir_setting.enable()
        self.addCleanup(local_dir_setting.disable)

    def _archive(self) -> Uploaded_File:
        with self.captureOnCommitCallbacks(execute=True):
            archive_uploaded_file(self.product, None, None, self.file, "report.json", "Trivy / 1.0")
        return Uploaded_File.objects.latest("pk")

    def _create(self, storage_state: str, content: bytes | None = None, **age: float) -> Uploaded_File:
        uploaded_file = Uploaded_File.objects.create(
            created=timezone.now() - timedelta(**age),
            product_id=4711,
            product_name="product",
            filename="report.json",
            size=len(CONTENT),
            sha256=SHA256,
            object_key=f"4711/{Uploaded_File.objects.count()}",
            bucket="old-bucket" if storage_state == Storage_State.STORAGE_STATE_STORED else "",
            storage_state=storage_state,
        )
        if content is not None:
            self._path(uploaded_file).write_bytes(content)
        return uploaded_file

    def _path(self, uploaded_file: Uploaded_File) -> Path:
        return self.local_dir / uploaded_file.object_key.replace("/", "_")

    def _tmp_path(self, uploaded_file: Uploaded_File) -> Path:
        return self.local_dir / f"{self._path(uploaded_file).name}.tmp"

    def _assert_state(self, storage_state: str, *uploaded_files: Uploaded_File) -> None:
        for uploaded_file in uploaded_files:
            uploaded_file.refresh_from_db()
            self.assertEqual(storage_state, uploaded_file.storage_state)


class TestArchiveUploadedFile(UploadedFileTestCase):
    def test_transfer_after_commit(self) -> None:
        with self.captureOnCommitCallbacks(execute=True):
            archive_uploaded_file(self.product, None, None, self.file, "report.json", "Trivy / 1.0")
            uploaded_file = Uploaded_File.objects.get()
            self.assertEqual(Storage_State.STORAGE_STATE_PENDING, uploaded_file.storage_state)
            self.put_object.assert_not_called()

        self._assert_state(Storage_State.STORAGE_STATE_STORED, uploaded_file)
        self.assertEqual("", uploaded_file.storage_error)
        self.assertEqual(SHA256, uploaded_file.sha256)
        self.assertEqual(len(CONTENT), uploaded_file.size)
        self.assertEqual("product", uploaded_file.product_name)
        self.assertEqual("report.json", uploaded_file.filename)
        self.assertEqual("Trivy / 1.0", uploaded_file.scanner)
        self.assertEqual("bucket", uploaded_file.bucket)
        self.mock_get_client.assert_called_once_with(False)
        # No encryption header, the bucket encrypts
        self.put_object.assert_called_once_with(
            Bucket="bucket", Key=uploaded_file.object_key, Body=self.file.file, Metadata=ANY
        )

    def test_whole_file_is_transferred(self) -> None:
        bodies = []
        self.put_object.side_effect = lambda **kwargs: bodies.append(kwargs["Body"].read())

        self._archive()

        self.assertEqual([CONTENT], bodies)

    def test_transfer_error_marks_failed(self) -> None:
        for error in (OUTAGE, _client_error("InvalidArgument" * 30)):
            self.put_object.side_effect = error

            uploaded_file = self._archive()

            self.assertEqual(Storage_State.STORAGE_STATE_FAILED, uploaded_file.storage_state)
            self.assertEqual(str(error)[:255], uploaded_file.storage_error)
            self.assertEqual("", uploaded_file.bucket)

    def test_rollback_leaves_nothing(self) -> None:
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with self.assertRaises(RuntimeError), transaction.atomic():
                archive_uploaded_file(self.product, None, None, self.file, "report.json", "")
                raise RuntimeError

        self.assertEqual([], callbacks)
        self.assertFalse(Uploaded_File.objects.exists())
        self.put_object.assert_not_called()

    def test_needs_bucket_and_setting(self) -> None:
        for bucket, enabled in (("", True), ("bucket", False)):
            with self.subTest(bucket=bucket, enabled=enabled), override_settings(S3_BUCKET=bucket):
                self._enable_archive(enabled)
                with self.captureOnCommitCallbacks(execute=True) as callbacks:
                    archive_uploaded_file(self.product, None, None, self.file, "report.json", "")

                self.assertEqual([], callbacks)
                self.assertFalse(Uploaded_File.objects.exists())
                self.mock_get_client.assert_not_called()

    def test_same_file_twice(self) -> None:
        self.assertNotEqual(self._archive().object_key, self._archive().object_key)
        self.assertEqual(2, Uploaded_File.objects.count())

    @patch(f"{SERVICE}.timezone.now", return_value=datetime(2026, 12, 5, 1, 3, 44, tzinfo=dt_timezone.utc))
    def test_key(self, _: MagicMock) -> None:
        uploaded_file = self._archive()

        self.assertRegex(
            uploaded_file.object_key, r"^4711-product/2026/12/05/010344-Trivy-1\.0-[0-9a-f]{8}-report\.json$"
        )
        self.assertEqual(datetime(2026, 12, 5, 1, 3, 44, tzinfo=dt_timezone.utc), uploaded_file.created)

    def test_key_of_unsafe_names(self) -> None:
        for product_name, filename, key in (
            ("Thẻ / tín dụng", "../../x y.json", r"4711-The-tin-dung/DATE-Trivy-ID-x-y\.json"),
            ("支付", "报告", r"4711/DATE-Trivy-ID"),
            ("..", "..", r"4711/DATE-Trivy-ID"),
            ("a\nb?c#d%2F", "\\\\host\\r.json", r"4711-a-b-c-d-2F/DATE-Trivy-ID-host-r\.json"),
        ):
            with self.subTest(product_name=product_name, filename=filename):
                archive_uploaded_file(Product(id=4711, name=product_name), None, None, self.file, filename, "Trivy")

                uploaded_file = Uploaded_File.objects.latest("pk")
                key = key.replace("DATE", r"\d{4}/\d\d/\d\d/\d{6}").replace("ID", "[0-9a-f]{8}")
                self.assertRegex(uploaded_file.object_key, f"^{key}$")
                self.assertEqual(product_name, uploaded_file.product_name)
                self.assertEqual(filename, uploaded_file.filename)

    def test_long_names(self) -> None:
        self._use_local_dir()
        self.put_object.side_effect = OUTAGE
        with self.captureOnCommitCallbacks(execute=True):
            archive_uploaded_file(
                Product(id=2**63 - 1, name="ộ" * 255),
                Branch(name="ộ" * 255),
                Service(name="ộ" * 255),
                self.file,
                "ộ" * 250 + ".json",
                "s" * 300,
            )

        uploaded_file = Uploaded_File.objects.get()
        self.assertEqual("s" * 255, uploaded_file.scanner)
        self.assertTrue(uploaded_file.object_key.endswith("o.json"))
        # Written, so its name is not too long for the file system
        self.assertEqual(Storage_State.STORAGE_STATE_LOCAL, uploaded_file.storage_state)
        # S3 allows 2 KB of metadata, OpenStack Swift 256 characters per value
        metadata = self.put_object.call_args.kwargs["Metadata"]
        self.assertEqual(256, max(len(value) for value in metadata.values()))
        self.assertLessEqual(sum(len(key) + len(value) for key, value in metadata.items()), 2048)
        self.assertEqual(SHA256, metadata["sha256"])

    def test_metadata(self) -> None:
        with self.captureOnCommitCallbacks(execute=True):
            archive_uploaded_file(
                self.product, Branch(name="feature/ü  x"), Service(name="api"), self.file, "bá cáo.json", "Trivy / 1.0"
            )

        # Percent-encoded: headers are ASCII, and spaces in a row can break the signature
        self.assertEqual(
            {
                "filename": "b%C3%A1%20c%C3%A1o.json",
                "product": "product",
                "branch": "feature/%C3%BC%20%20x",
                "service": "api",
                "scanner": "Trivy%20/%201.0",
                "sha256": SHA256,
            },
            self.put_object.call_args.kwargs["Metadata"],
        )

    @patch(f"{SERVICE}.get_current_user", return_value=None)
    def test_metadata_without_empty_values_and_user(self, mock_get_current_user: MagicMock) -> None:
        mock_get_current_user.return_value = User.objects.create(username="uploader", full_name="Up Loader")

        self._archive()

        self.assertEqual(
            {"filename", "product", "scanner", "sha256"}, set(self.put_object.call_args.kwargs["Metadata"])
        )

    @patch(f"{SERVICE}.get_current_user")
    def test_user(self, mock_get_current_user: MagicMock) -> None:
        user = User.objects.create(username="uploader", full_name="Up Loader")
        for current_user, full_name in ((user, "Up Loader"), (None, "")):
            mock_get_current_user.return_value = current_user

            uploaded_file = self._archive()

            self.assertEqual(current_user, uploaded_file.user)
            self.assertEqual(full_name, uploaded_file.user_full_name)


class TestLocalCopy(UploadedFileTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._use_local_dir()
        self.put_object.side_effect = OUTAGE

    def test_failed_transfer_keeps_local_copy(self) -> None:
        uploaded_file = self._archive()

        self.assertEqual(Storage_State.STORAGE_STATE_LOCAL, uploaded_file.storage_state)
        self.assertEqual(str(OUTAGE), uploaded_file.storage_error)
        path = self._path(uploaded_file)
        self.assertEqual(CONTENT, path.read_bytes())
        self.assertEqual(0o600, stat.S_IMODE(path.stat().st_mode))
        self.assertEqual([path.name], os.listdir(self.local_dir))
        self.mock_get_client.assert_called_with(True)

    def test_successful_transfer_writes_no_local_copy(self) -> None:
        self.put_object.side_effect = None

        self.assertEqual(Storage_State.STORAGE_STATE_STORED, self._archive().storage_state)
        self.assertEqual([], os.listdir(self.local_dir))

    def test_missing_directory_marks_failed(self) -> None:
        missing_dir = self.local_dir / "missing"
        with override_settings(UPLOADED_FILES_LOCAL_DIR=str(missing_dir)):
            uploaded_file = self._archive()

        self.assertEqual(Storage_State.STORAGE_STATE_FAILED, uploaded_file.storage_state)
        self.assertIn("No such file or directory", uploaded_file.storage_error)
        self.assertIn(str(OUTAGE), uploaded_file.storage_error)
        self.assertFalse(missing_dir.exists())

    def test_full_disk_marks_failed(self) -> None:
        with patch(f"{SERVICE}.os.replace", side_effect=OSError(errno.ENOSPC, "No space left on device")):
            uploaded_file = self._archive()

        self.assertEqual(Storage_State.STORAGE_STATE_FAILED, uploaded_file.storage_state)
        self.assertIn("No space left on device", uploaded_file.storage_error)
        self.assertEqual([], os.listdir(self.local_dir))

    @override_settings(UPLOADED_FILES_LOCAL_DIR="")
    def test_without_directory_failed_is_final(self) -> None:
        self.assertEqual(Storage_State.STORAGE_STATE_FAILED, self._archive().storage_state)
        self.mock_get_client.assert_called_once_with(False)


class TestRetryUploadedFiles(UploadedFileTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._use_local_dir()

    def _create_local(self, content: bytes | None = CONTENT, **age: float) -> Uploaded_File:
        return self._create(Storage_State.STORAGE_STATE_LOCAL, content, **age)

    def test_retry_stores_and_deletes_local_copy(self) -> None:
        uploaded_file = self._create_local()
        bodies = []

        def put_object(**kwargs) -> None:
            # Not deleted before the storage has confirmed the transfer
            self.assertTrue(self._path(uploaded_file).exists())
            bodies.append(kwargs["Body"].read())

        self.put_object.side_effect = put_object

        retry_uploaded_files()

        self.assertEqual([CONTENT], bodies)
        self.put_object.assert_called_once_with(
            Bucket="bucket",
            Key=uploaded_file.object_key,
            Body=ANY,
            Metadata={"filename": "report.json", "product": "product", "sha256": SHA256},
        )
        self.mock_get_client.assert_called_once_with(False)
        self._assert_state(Storage_State.STORAGE_STATE_STORED, uploaded_file)
        self.assertEqual("", uploaded_file.storage_error)
        self.assertEqual("bucket", uploaded_file.bucket)
        self.assertFalse(self._path(uploaded_file).exists())

    def test_retry_failure_keeps_local_copy(self) -> None:
        uploaded_file = self._create_local()
        self.put_object.side_effect = OUTAGE

        retry_uploaded_files()

        self._assert_state(Storage_State.STORAGE_STATE_LOCAL, uploaded_file)
        self.assertEqual(str(OUTAGE), uploaded_file.storage_error)
        self.assertTrue(self._path(uploaded_file).exists())

    def test_retry_stops_after_failures_in_a_row(self) -> None:
        for _ in range(5):
            self._create_local()
        self.put_object.side_effect = OUTAGE

        retry_uploaded_files()

        self.assertEqual(3, self.put_object.call_count)

    def test_retry_rejected_files_do_not_block_others(self) -> None:
        rejected = [self._create_local() for _ in range(3)]
        accepted = self._create_local()
        rejected_keys = [uploaded_file.object_key for uploaded_file in rejected]

        def put_object(**kwargs) -> None:
            if kwargs["Key"] in rejected_keys:
                raise _client_error("InvalidArgument")

        self.put_object.side_effect = put_object

        # The order is random, a run does not reach the accepted file if it is the last of the four
        for _ in range(50):
            retry_uploaded_files()

        self._assert_state(Storage_State.STORAGE_STATE_STORED, accepted)
        self._assert_state(Storage_State.STORAGE_STATE_LOCAL, *rejected)

    def test_retry_local_copy_not_visible_keeps_state(self) -> None:
        not_visible = [self._create_local(content=None) for _ in range(4)]
        visible = self._create_local()

        with self.assertLogs("secobserve.import_observations", "WARNING") as logs:
            retry_uploaded_files()

        self.assertEqual(1, len(logs.output))
        self.assertIn("4 local copies of uploaded files cannot be read", logs.output[0])
        self.assertIn("volume", logs.output[0])
        self._assert_state(Storage_State.STORAGE_STATE_LOCAL, *not_visible)
        self._assert_state(Storage_State.STORAGE_STATE_STORED, visible)

    def test_retry_changed_local_copy_is_not_transferred(self) -> None:
        uploaded_file = self._create_local(content=b"changed")

        retry_uploaded_files()

        self.put_object.assert_not_called()
        self._assert_state(Storage_State.STORAGE_STATE_LOCAL, uploaded_file)
        self.assertTrue(self._path(uploaded_file).exists())

    def test_retry_days_over_fails_for_good(self) -> None:
        old = self._create_local(days=8)
        recent = self._create_local(days=6)
        self.put_object.side_effect = OUTAGE

        retry_uploaded_files()

        self._assert_state(Storage_State.STORAGE_STATE_FAILED, old)
        self.assertEqual(f"Not stored within 7 days: {OUTAGE}", old.storage_error)
        self.assertFalse(self._path(old).exists())
        self._assert_state(Storage_State.STORAGE_STATE_LOCAL, recent)
        self.assertTrue(self._path(recent).exists())

    def test_retry_days_over_but_storage_is_back(self) -> None:
        uploaded_file = self._create_local(days=8)

        retry_uploaded_files()

        self._assert_state(Storage_State.STORAGE_STATE_STORED, uploaded_file)

    @patch(f"{SERVICE}.BULK_BATCH_SIZE", 1)
    def test_retry_days_over_waits_for_backlog(self) -> None:
        uploaded_files = [self._create_local(days=8) for _ in range(2)]

        retry_uploaded_files()
        waiting = Uploaded_File.objects.get(storage_state=Storage_State.STORAGE_STATE_LOCAL)
        self.assertTrue(self._path(waiting).exists())

        retry_uploaded_files()
        self._assert_state(Storage_State.STORAGE_STATE_STORED, *uploaded_files)

    def test_retry_days_over_not_visible(self) -> None:
        uploaded_file = self._create_local(content=None, days=8)

        retry_uploaded_files()

        self._assert_state(Storage_State.STORAGE_STATE_FAILED, uploaded_file)

    def test_retry_ignores_other_states(self) -> None:
        states = (
            Storage_State.STORAGE_STATE_PENDING,
            Storage_State.STORAGE_STATE_STORED,
            Storage_State.STORAGE_STATE_FAILED,
        )
        uploaded_files = [self._create(state, CONTENT, days=8) for state in states]

        retry_uploaded_files()

        self.put_object.assert_not_called()
        for state, uploaded_file in zip(states, uploaded_files):
            self._assert_state(state, uploaded_file)

    def test_retry_after_archive_is_disabled(self) -> None:
        uploaded_file = self._create_local()
        self._enable_archive(False)

        retry_uploaded_files()

        self._assert_state(Storage_State.STORAGE_STATE_STORED, uploaded_file)

    def test_retry_without_directory_or_bucket(self) -> None:
        uploaded_file = self._create_local(days=8)

        for setting in ("UPLOADED_FILES_LOCAL_DIR", "S3_BUCKET"):
            with override_settings(**{setting: ""}):
                retry_uploaded_files()

        self.mock_get_client.assert_not_called()
        self._assert_state(Storage_State.STORAGE_STATE_LOCAL, uploaded_file)


class TestHousekeeping(UploadedFileTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._set_retention(12)

    def _set_retention(self, months: int) -> None:
        settings = Settings.load()
        settings.uploaded_file_retention_months = months
        settings.save()

    def _create_old(self, storage_state: str = Storage_State.STORAGE_STATE_STORED, **kwargs) -> Uploaded_File:
        return self._create(storage_state, days=12 * 31 + 1, **kwargs)

    def test_delete_old_uploaded_files(self) -> None:
        old = self._create_old()
        recent = self._create(Storage_State.STORAGE_STATE_STORED, days=12 * 31 - 1)
        # The record is deleted after the object
        self.delete_object.side_effect = lambda **_: self.assertTrue(Uploaded_File.objects.filter(pk=old.pk).exists())

        self.assertEqual((1, 0), delete_old_uploaded_files())

        # Not the configured bucket, there the object is missing and would count as deleted
        self.delete_object.assert_called_once_with(Bucket="old-bucket", Key=old.object_key)
        self.assertEqual([recent], list(Uploaded_File.objects.all()))

    def test_delete_after_archive_is_disabled(self) -> None:
        self._create_old()
        self._enable_archive(False)

        self.assertEqual((1, 0), delete_old_uploaded_files())

    def test_keep_forever(self) -> None:
        self._set_retention(0)
        self._create_old()

        self.assertEqual((0, 0), delete_old_uploaded_files())

        self.mock_get_client.assert_not_called()
        self.assertEqual(1, Uploaded_File.objects.count())

    @override_settings(S3_BUCKET="")
    def test_no_bucket_keeps_records(self) -> None:
        self._create_old()

        self.assertEqual((0, 0), delete_old_uploaded_files())

        self.mock_get_client.assert_not_called()
        self.assertEqual(1, Uploaded_File.objects.count())

    @patch(f"{SERVICE}.BULK_BATCH_SIZE", 2)
    def test_failed_delete_keeps_record_and_continues(self) -> None:
        uploaded_files = [self._create_old() for _ in range(6)]
        self.delete_object.side_effect = [None, *[_client_error("AccessDenied")] * 4, None]

        self.assertEqual((2, 4), delete_old_uploaded_files())

        self.assertEqual(uploaded_files[1:5], list(Uploaded_File.objects.order_by("pk")))

    def test_missing_object_counts_as_deleted(self) -> None:
        self._create_old()
        self.delete_object.side_effect = _client_error("NoSuchKey")

        self.assertEqual((1, 0), delete_old_uploaded_files())

        self.assertFalse(Uploaded_File.objects.exists())

    def test_missing_bucket_keeps_records(self) -> None:
        self._create_old()
        self.delete_object.side_effect = _client_error("NoSuchBucket")

        self.assertEqual((0, 1), delete_old_uploaded_files())

        self.assertEqual(1, Uploaded_File.objects.count())

    def test_stops_in_an_outage(self) -> None:
        uploaded_files = [self._create_old() for _ in range(3)]
        self.delete_object.side_effect = [None, OUTAGE]

        self.assertEqual((1, 2), delete_old_uploaded_files())

        self.assertEqual(2, self.delete_object.call_count)
        self.assertEqual(uploaded_files[1:], list(Uploaded_File.objects.order_by("pk")))

    def test_stops_when_storage_answers_with_server_error(self) -> None:
        uploaded_files = [self._create_old() for _ in range(3)]
        self.delete_object.side_effect = [None, _client_error("ServiceUnavailable", 503)]

        self.assertEqual((1, 2), delete_old_uploaded_files())

        self.assertEqual(2, self.delete_object.call_count)
        self.assertEqual(uploaded_files[1:], list(Uploaded_File.objects.order_by("pk")))

    def test_pending_and_failed_records_expire_too(self) -> None:
        self._create_old(Storage_State.STORAGE_STATE_PENDING)
        self._create_old(Storage_State.STORAGE_STATE_FAILED)

        self.assertEqual((2, 0), delete_old_uploaded_files())

        # An interrupted transfer can have reached the storage
        self.assertEqual(2, self.delete_object.call_count)
        self.assertEqual("bucket", self.delete_object.call_args.kwargs["Bucket"])
        self.assertFalse(Uploaded_File.objects.exists())

    def test_local_copy_is_deleted_with_record(self) -> None:
        self._use_local_dir()
        uploaded_file = self._create_old(Storage_State.STORAGE_STATE_LOCAL, content=CONTENT)
        self._tmp_path(uploaded_file).touch()

        self.assertEqual((1, 0), delete_old_uploaded_files())

        self.assertEqual([], os.listdir(self.local_dir))
        self.assertFalse(Uploaded_File.objects.exists())

    def test_local_copy_delete_error_keeps_record(self) -> None:
        self._use_local_dir()
        self._create_old(Storage_State.STORAGE_STATE_LOCAL, content=CONTENT)

        with patch(f"{SERVICE}.Path.unlink", side_effect=PermissionError):
            self.assertEqual((0, 1), delete_old_uploaded_files())

        self.assertEqual(1, Uploaded_File.objects.count())

    def test_local_records_stay_without_directory(self) -> None:
        local = self._create_old(Storage_State.STORAGE_STATE_LOCAL)
        self._create_old()

        self.assertEqual((1, 0), delete_old_uploaded_files())

        self.assertEqual([local], list(Uploaded_File.objects.all()))

    def test_resolve_interrupted_transfers(self) -> None:
        self._use_local_dir()
        half_written = self._create(Storage_State.STORAGE_STATE_PENDING, CONTENT, minutes=61)
        self._path(half_written).rename(self._tmp_path(half_written))
        complete = self._create(Storage_State.STORAGE_STATE_PENDING, CONTENT, minutes=61)
        running = self._create(Storage_State.STORAGE_STATE_PENDING, minutes=59)
        stored = self._create(Storage_State.STORAGE_STATE_STORED, hours=2)

        resolve_interrupted_transfers()

        self._assert_state(Storage_State.STORAGE_STATE_FAILED, half_written)
        self.assertEqual("Transfer was interrupted", half_written.storage_error)
        self.assertFalse(self._tmp_path(half_written).exists())
        self._assert_state(Storage_State.STORAGE_STATE_LOCAL, complete)
        self.assertEqual("Transfer was interrupted", complete.storage_error)
        self.assertTrue(self._path(complete).exists())
        self._assert_state(Storage_State.STORAGE_STATE_PENDING, running)
        self._assert_state(Storage_State.STORAGE_STATE_STORED, stored)
