# Uploaded files

SecObserve can keep the original file of every upload of observations or SBOMs in an S3-compatible object storage, for audits and to compare the observations with the report they came from. The archive is disabled by default, see [Configuration](#configuration).

Every successful upload gets its own entry with the unchanged file, a later upload with the same file name does not replace it. These files are not kept:

* Results of [API imports](../integrations/api_import.md) and ScanCode.io, there is no uploaded file.
* Uploads that were rejected, e.g. because no parser was found.
* Uploads from before the archive was enabled or while it is disabled.

## List and download

The tab **Vulnerability Checks** of a Product shows its uploaded files with the time, branch / version, service, file name, scanner, size, user and storage state. The list is visible for the roles `Maintainer` and `Owner`, see [Users and permissions](users_permissions.md). Clicking on an entry shows the SHA-256 hash and explains why a file is not in the storage. The error message of the storage is only visible for superusers, because it can contain internal addresses and paths.

| Storage state | Meaning |
|---------------|---------|
| `Pending` | The transfer to the storage is not finished. |
| `Stored`  | The file is in the storage and can be downloaded. |
| `Local`   | The storage failed, the file is kept locally and the transfer is retried. |
| `Failed`  | The file could not be stored and is lost. |

To prove that a file was not changed, compare the SHA-256 hash of the downloaded file with the one in the list.

Entries and files are kept when their branch / version, service or Product is deleted. The files of deleted Products can only be listed and downloaded by superusers with the REST API.

Every download is recorded in the [Audit trail](audit_trail.md) of the Product with the action `Downloaded`, unless the audit trail is switched off. Direct access to the storage does not appear there.

## When the storage fails

An import never fails because of the storage. The transfer starts after the import is finished, only the response of the upload waits for it.

If `UPLOADED_FILES_LOCAL_DIR` is set, the file is written to this directory when the transfer fails, and the background tasks retry the transfer every 5 minutes. The local copy is deleted when the storage has confirmed the file. If the transfer does not succeed within the number of days in the setting **Local copies of uploaded files (days)**, 7 by default, the local copy is deleted and the state changes to `Failed`.

Without `UPLOADED_FILES_LOCAL_DIR` a failed transfer is final, and an upload can take up to about 40 seconds longer while the storage does not respond. With the directory it is up to about 15 seconds.

The directory has to be on a volume:

* The `api` and the `background` containers must both mount it. With `architecture: ha` of the Helm chart this requires a volume with the access mode `ReadWriteMany`, set with `backend.volumes` and `backend.volumeMounts`.
* It must be writable for the user `1001` and large enough for the uploads of the configured days. If it is full or missing, failed transfers are final.
* The warning `local copies of uploaded files cannot be read` in the log of the `background` container means that it does not see the files, most likely because the volume is not shared.

## Retention

The setting **Uploaded files retention (months)** defines after how many months files are deleted together with their entries, `0` keeps them forever. A month counts as 31 days. The files are deleted by the housekeeping background task. If a file cannot be deleted, its entry stays, the task `Housekeeping` is marked as failed and the next run tries it again.

## Configuration

!!! warning
    Reports of secret scanners contain the found secrets in plaintext. SecObserve redacts them in its database, but the archive keeps the original file. Everyone who can read the bucket or the volume with the local copies can read these secrets.

The archive needs two steps:

1. Configure the storage with the `S3_` [environment variables](../getting_started/configuration.md#backend). All variables have to be set for the `api` and the `background` containers.
2. Activate `Enable archive of uploaded files` in the `Features` section of the [Settings](../getting_started/configuration.md#administration-in-secobserve).

If the archive is disabled again, new uploads are not kept and the list of uploaded files is hidden in the user interface. Files that are already in the archive stay there until the end of their retention, and transfers that have failed are still retried.

Any storage service can be used that supports the S3 API with signature version 4. Services other than AWS need `S3_ENDPOINT_URL`, the region name of the service in `S3_REGION` and in most cases `path` as `S3_ADDRESSING_STYLE`. If the service uses a certificate of an internal CA, set `AWS_CA_BUNDLE` to the path of a file with the CA certificates.

It has been tested with SeaweedFS 4.59 and Garage 2.1.0.

Every entry keeps the name of its bucket. After another bucket has been configured, the files in the previous one can still be downloaded and are deleted after their retention, as long as the credentials have access to it. Before changing to another storage service, copy the bucket with the same name and the same keys.

### Structure of the bucket

The files can be found in the bucket without SecObserve, sorted by Product and day (UTC):

```text
<product id>-<product name>/<year>/<month>/<day>/<time>-<scanner>-<random part>-<file name>

12-web-shop/2026/12/25/110344-Trivy-0.68-63f35c7e-report.json
```

* Characters other than ASCII letters, digits, `.`, `_` and `-` are replaced or removed, long names are cut.
* After a Product has been renamed, new files are stored in a directory with the new name. Both directories start with the same id.
* The metadata of every object contains `filename`, `product`, `branch`, `service`, `scanner` and `sha256`. The values are percent-encoded and cut after 256 characters. The user is only stored in the database.
* Everyone who can list the bucket sees the names of the Products and files.

### Requirements for the bucket

* The credentials need the permissions `s3:PutObject`, `s3:GetObject` and `s3:DeleteObject`. With AWS also `s3:ListBucket`, otherwise the download of a file that is missing in the bucket fails with an internal error instead of `404`.
* Encryption has to be enabled on the bucket before the archive is enabled. SecObserve does not send an encryption header and does not check the bucket. AWS encrypts new objects by default.
* Object Lock and bucket policies that deny uploads without an encryption header are not supported.
* With versioning, deleted files stay in the bucket as noncurrent versions, a lifecycle rule has to remove them. No lifecycle rule should delete files before the retention ends.
