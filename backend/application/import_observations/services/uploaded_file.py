import hashlib
import logging
import os
import re
import unicodedata
from datetime import datetime, timedelta
from functools import lru_cache, partial
from pathlib import Path
from typing import IO, Any, Optional
from urllib.parse import quote
from uuid import uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings as django_settings
from django.core.files.base import File
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound

from application.access_control.services.current_user import get_current_user
from application.audit_trail.services.audit_trail import create_audit_event
from application.audit_trail.types import Audit_Action, Audit_Object_Type
from application.commons.models import Settings
from application.core.models import Branch, Product, Service
from application.core.queries.product import get_product_by_id
from application.import_observations.models import Uploaded_File
from application.import_observations.types import Storage_State

logger = logging.getLogger("secobserve.import_observations")

BULK_BATCH_SIZE = 1000
MAX_FAILURES_IN_A_ROW = 3


@lru_cache(maxsize=2)
def _get_client(quick: bool) -> Any:
    # Created at first use, so every worker process has its own clients; clients are thread-safe
    return boto3.session.Session().client(
        "s3",
        endpoint_url=django_settings.S3_ENDPOINT_URL or None,
        region_name=django_settings.S3_REGION,
        config=Config(
            # quick: the response of an upload waits for it and a local copy is the fallback
            connect_timeout=3 if quick else 5,
            read_timeout=10 if quick else 20,
            retries={"total_max_attempts": 1 if quick else 2, "mode": "standard"},
            s3={"addressing_style": django_settings.S3_ADDRESSING_STYLE},
            # Not every S3 service accepts the checksum trailer that boto3 sends by default since 1.36
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def archive_uploaded_file(  # pylint: disable=too-many-positional-arguments
    product: Product, branch: Optional[Branch], service: Optional[Service], file: File, filename: str, scanner: str
) -> None:
    # Files that are already in the archive stay under control of the retry and the retention when it is disabled
    if not django_settings.S3_BUCKET or not Settings.load().feature_uploaded_file_archive:
        return

    sha256 = hashlib.sha256()
    # chunks() starts at the beginning, the parser detection has read the file to its end
    for chunk in file.chunks():
        sha256.update(chunk)
    user = get_current_user()
    now = timezone.now()
    uploaded_file = Uploaded_File.objects.create(
        created=now,
        user=user,
        user_full_name=user.full_name if user else "",
        product_id=product.pk,
        product_name=product.name,
        branch_name=branch.name if branch else "",
        service_name=service.name if service else "",
        filename=filename,
        scanner=scanner[:255],
        size=file.size,
        sha256=sha256.hexdigest(),
        object_key=_get_object_key(product, now, scanner, filename),
    )
    # After the commit: a rollback leaves neither record nor object, the product is not locked anymore
    # and the file is still open, it is closed with the response
    transaction.on_commit(partial(_transfer, uploaded_file, file), robust=True)


def _get_object_key(product: Product, created: datetime, scanner: str, filename: str) -> str:
    # Readable in the bucket without the database. The random part avoids collisions, the lengths keep the key below
    # 251 characters: the limit of a file name for the local copy with its suffix. The end of a file name is the
    # extension. The id comes first, because the name of a product can change.
    directory = (str(product.pk), _get_key_part(product.name)[:60])
    name = (f"{created:%H%M%S}", _get_key_part(scanner)[:30], uuid4().hex[:8], _get_key_part(filename)[-100:])
    return f"{'-'.join(filter(None, directory))}/{created:%Y/%m/%d}/{'-'.join(filter(None, name))}"


def _get_key_part(name: str) -> str:
    # No separators and no dots at the start, so a name cannot change the path
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9._-]+", "-", ascii_name).strip("-.")


def _put_object(uploaded_file: Uploaded_File, body: Any, quick: bool) -> None:
    metadata = {
        "filename": uploaded_file.filename,
        "product": uploaded_file.product_name,
        "branch": uploaded_file.branch_name,
        "service": uploaded_file.service_name,
        "scanner": uploaded_file.scanner,
        "sha256": uploaded_file.sha256,
    }
    # No encryption header: the bucket encrypts, and a service that does not know the header fails every transfer
    _get_client(quick).put_object(
        Bucket=django_settings.S3_BUCKET,
        Key=uploaded_file.object_key,
        Body=body,
        # Percent-encoded, headers are ASCII; cut because S3 rejects more than 2 KB and OpenStack Swift more than
        # 256 characters per value, the record has the full values
        Metadata={key: quote(value)[:256] for key, value in metadata.items() if value},
    )


def _transfer(uploaded_file: Uploaded_File, file: File) -> None:
    local_dir = django_settings.UPLOADED_FILES_LOCAL_DIR
    try:
        file.seek(0)
        # With a local copy as fallback the response waits for one short attempt only
        _put_object(uploaded_file, file.file, quick=bool(local_dir))
        uploaded_file.storage_state = Storage_State.STORAGE_STATE_STORED
        uploaded_file.bucket = django_settings.S3_BUCKET
    except Exception as e:
        # The import is committed, an error of the archive must not turn it into an error response
        logger.warning("Uploaded file %s could not be stored: %s", uploaded_file.pk, e)
        uploaded_file.storage_state = Storage_State.STORAGE_STATE_FAILED
        uploaded_file.storage_error = str(e)[:255]
        if local_dir:
            try:
                _write_local_copy(uploaded_file.object_key, file)
                uploaded_file.storage_state = Storage_State.STORAGE_STATE_LOCAL
            except Exception as local_e:
                logger.warning("Uploaded file %s could not be kept locally: %s", uploaded_file.pk, local_e)
                uploaded_file.storage_error = f"Local copy: {local_e} / {e}"[:255]
    uploaded_file.save(update_fields=["storage_state", "storage_error", "bucket"])


def _local_path(object_key: str) -> str:
    # Without subdirectories, nobody would delete the empty ones
    return os.path.join(django_settings.UPLOADED_FILES_LOCAL_DIR, object_key.replace("/", "_"))


def _write_local_copy(object_key: str, file: File) -> None:
    path = _local_path(object_key)
    temporary_path = path + ".tmp"
    try:
        # Only for the application user, reports can contain secrets
        with open(os.open(temporary_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as local_file:
            for chunk in file.chunks():
                local_file.write(chunk)
            local_file.flush()
            os.fsync(local_file.fileno())
        # Atomic, so a file with its final name is always complete
        os.replace(temporary_path, path)
    except OSError:
        # Nothing half-written stays, least of all on a full disk
        Path(temporary_path).unlink(missing_ok=True)
        raise


def _open_local_copy(uploaded_file: Uploaded_File) -> Optional[IO[bytes]]:
    path = _local_path(uploaded_file.object_key)
    try:
        with open(path, "rb") as local_file:
            unchanged = hashlib.file_digest(local_file, "sha256").hexdigest() == uploaded_file.sha256
        if unchanged:
            return open(path, "rb")
    except OSError:
        return None
    logger.warning("Local copy of uploaded file %s has changed, it is not transferred", uploaded_file.pk)
    return None


def _delete_local_copy(object_key: str) -> bool:
    if not django_settings.UPLOADED_FILES_LOCAL_DIR:
        return True
    path = _local_path(object_key)
    try:
        Path(path).unlink(missing_ok=True)
        Path(path + ".tmp").unlink(missing_ok=True)
    except OSError as e:
        logger.warning("Local copy %s could not be deleted: %s", path, e)
        return False
    return True


def retry_uploaded_files() -> None:
    local_dir = django_settings.UPLOADED_FILES_LOCAL_DIR
    if not django_settings.S3_BUCKET or not local_dir:
        return

    local_files = Uploaded_File.objects.filter(storage_state=Storage_State.STORAGE_STATE_LOCAL)
    stored = failed_in_a_row = unreadable = 0
    # In random order, so that files that the storage rejects or that cannot be read don't block the others for good
    for uploaded_file in local_files.order_by("?")[:BULK_BATCH_SIZE]:
        # During an outage the run ends early, the next one tries again
        if failed_in_a_row == MAX_FAILURES_IN_A_ROW:
            break
        local_file = _open_local_copy(uploaded_file)
        if not local_file:
            # Not readable here is not lost: the state stays until the days are over
            unreadable += 1
            continue
        try:
            with local_file:
                _put_object(uploaded_file, local_file, quick=False)
        except Exception as e:
            # Every error here counts for the storage, its timeouts are OSErrors like the errors of a file
            failed_in_a_row += 1
            local_files.filter(pk=uploaded_file.pk).update(storage_error=str(e)[:255])
            continue
        failed_in_a_row = 0
        # The storage has confirmed the transfer, only now the local copy is deleted
        stored += local_files.filter(pk=uploaded_file.pk).update(
            storage_state=Storage_State.STORAGE_STATE_STORED,
            storage_error="",
            bucket=django_settings.S3_BUCKET,
        )
        _delete_local_copy(uploaded_file.object_key)
    if unreadable:
        logger.warning(
            "%s local copies of uploaded files cannot be read in %s. If api and background run in separate "
            "containers, the directory has to be a volume that both of them mount.",
            unreadable,
            local_dir,
        )

    # If the storage works again, copies that this run did not reach get their attempt before their days count
    if not stored:
        _expire_local_copies()


def _expire_local_copies() -> None:
    days = Settings.load().uploaded_file_local_copy_days
    local_files = Uploaded_File.objects.filter(storage_state=Storage_State.STORAGE_STATE_LOCAL)
    expired = 0
    for uploaded_file in local_files.filter(created__lt=timezone.now() - timedelta(days=days)):
        if _delete_local_copy(uploaded_file.object_key):
            expired += local_files.filter(pk=uploaded_file.pk).update(
                storage_state=Storage_State.STORAGE_STATE_FAILED,
                storage_error=f"Not stored within {days} days: {uploaded_file.storage_error}"[:255],
            )
    if expired:
        logger.warning(
            "%s uploaded files were not stored within %s days, their local copies are deleted", expired, days
        )


def resolve_interrupted_transfers() -> None:
    pending_files = Uploaded_File.objects.filter(
        storage_state=Storage_State.STORAGE_STATE_PENDING, created__lt=timezone.now() - timedelta(hours=1)
    )
    resolved = 0
    for uploaded_file in pending_files:
        storage_state = Storage_State.STORAGE_STATE_FAILED
        if django_settings.UPLOADED_FILES_LOCAL_DIR and os.path.isfile(_local_path(uploaded_file.object_key)):
            # The copy is complete, only the update of the record was interrupted
            storage_state = Storage_State.STORAGE_STATE_LOCAL
        else:
            # A half-written copy may be left
            _delete_local_copy(uploaded_file.object_key)
        resolved += pending_files.filter(pk=uploaded_file.pk).update(
            storage_state=storage_state, storage_error="Transfer was interrupted"
        )
    if resolved:
        logger.warning("The transfer of %s uploaded files was interrupted", resolved)


def delete_old_uploaded_files() -> tuple[int, int]:
    retention_months = Settings.load().uploaded_file_retention_months
    # Without the bucket the objects cannot be deleted, so their records stay as well
    if not retention_months or not django_settings.S3_BUCKET:
        return 0, 0

    # A month counts as 31 days, like the retention of the audit trail
    old_files = Uploaded_File.objects.filter(created__lt=timezone.now() - timedelta(days=retention_months * 31))
    if not django_settings.UPLOADED_FILES_LOCAL_DIR:
        # Their local copies cannot be reached without the directory
        old_files = old_files.exclude(storage_state=Storage_State.STORAGE_STATE_LOCAL)
    deleted = last_pk = 0
    outage = False
    # Continued after the last primary key, records with a failed delete are not read again in this run
    while not outage and (batch := list(old_files.filter(pk__gt=last_pk).order_by("pk")[:BULK_BATCH_SIZE])):
        deleted_pks = []
        for uploaded_file in batch:
            last_pk = uploaded_file.pk
            try:
                if _delete_object(uploaded_file) and _delete_local_copy(uploaded_file.object_key):
                    deleted_pks.append(uploaded_file.pk)
            except (BotoCoreError, ClientError) as e:
                # No answer or a server error, every other object would fail as well; the next run continues
                logger.warning("Old uploaded files could not be deleted: %s", e)
                outage = True
                break
        # Only now, no record is deleted while its object or its local copy still exists
        deleted += Uploaded_File.objects.filter(pk__in=deleted_pks).delete()[0]
    # What is left has failed or was not reached in an outage
    return deleted, old_files.count()


def _delete_object(uploaded_file: Uploaded_File) -> bool:
    # In another bucket the object would be missing, which S3 answers like a successful delete.
    # A file without a bucket was not stored, but an interrupted transfer can have reached the configured one.
    bucket = uploaded_file.bucket or django_settings.S3_BUCKET
    try:
        # One request per object, delete_objects needs a request checksum that not every S3 service accepts
        _get_client(False).delete_object(Bucket=bucket, Key=uploaded_file.object_key)
    except ClientError as e:
        # Only a missing object is as good as deleted, a missing bucket is a wrong configuration
        if e.response["Error"]["Code"] == "NoSuchKey":
            return True
        if e.response["ResponseMetadata"]["HTTPStatusCode"] >= 500:
            raise
        logger.warning("Uploaded file %s could not be deleted: %s", uploaded_file.pk, e)
        return False
    return True


def open_uploaded_file(uploaded_file: Uploaded_File) -> Any:
    try:
        body = _get_client(False).get_object(Bucket=uploaded_file.bucket, Key=uploaded_file.object_key)["Body"]
    except ClientError as e:
        if e.response["Error"]["Code"] == "NoSuchKey":
            raise NotFound("The file is not in the storage") from e
        raise
    # Logged when the object is open: a download that was refused or has failed before is not one
    create_audit_event(
        # The product may be deleted, the event still belongs to the audit trail of that product
        get_product_by_id(uploaded_file.product_id)
        or Product(id=uploaded_file.product_id, name=uploaded_file.product_name),
        Audit_Object_Type.UPLOADED_FILE,
        uploaded_file.pk,
        uploaded_file.filename,
        Audit_Action.DOWNLOADED,
    )
    return body
