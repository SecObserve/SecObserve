# Configuration

## Deployment

A part of the configuration is done with environment variables, which need to be set when deploying SecObserve. How this is done depends on the deployment method, see [Installation](installation.md).

#### Backend

| Environment variable   | Optionality | Description |
|------------------------|:-----------:|-------------|
| `ADMIN_USER`           | mandatory   | Username of the administration user. The user will be created at the fist start of the backend. |
| `ADMIN_EMAIL`          | optional    | E-Mail of the administration user. |
| `ADMIN_PASSWORD`       | optional    | Initial password of the admin user. If it is not set, a random password will be created during startup and shown in the log. |
| `ALLOWED_HOSTS`        | mandatory   | Hostnames of the backend, see [Django settings ALLOWED_HOSTS](https://docs.djangoproject.com/en/5.1/ref/settings/#allowed-hosts). This can be a comma-separated list of hostnames. |
| `CORS_ALLOWED_ORIGINS` | mandatory   | URL of the frontend that is authorized to make cross-site HTTP requests. This can be a comma-separated list of URLs. |
| `DATABASE_HOST`        | mandatory   | Which host to use when connecting to the database. |
| `DATABASE_DB`          | mandatory   | The name of the database to use. |
| `DATABASE_PORT`        | mandatory   | The port to use when connecting to the database. |
| `DATABASE_USER`        | mandatory   | The username to use when connecting to the database. |
| `DATABASE_PASSWORD`    | mandatory   | The password to use when connecting to the database. |
| `DATABASE_ENGINE`      | mandatory   | The database backend to use. Supported database backends are `django.db.backends.mysql` and `django.db.backends.postgresql` |
| `DATABASE_KEEPALIVES_IDLE` | optional | PostgreSQL only: seconds of inactivity after which TCP keepalive probes are sent on database connections, see [libpq keepalives_idle](https://www.postgresql.org/docs/current/libpq-connect.html#LIBPQ-KEEPALIVES-IDLE). Default is `30`. |
| `DATABASE_KEEPALIVES_INTERVAL` | optional | PostgreSQL only: seconds between unanswered TCP keepalive probes. Default is `10`. |
| `DATABASE_KEEPALIVES_COUNT` | optional | PostgreSQL only: number of unanswered TCP keepalive probes after which the connection is considered dead. On Linux it is only used if `DATABASE_TCP_USER_TIMEOUT_MS` is `0`, otherwise the TCP user timeout decides. Default is `3`. |
| `DATABASE_TCP_USER_TIMEOUT_MS` | optional | PostgreSQL only: **milliseconds** that transmitted data or keepalive probes may remain unacknowledged before the connection is closed, see [libpq tcp_user_timeout](https://www.postgresql.org/docs/current/libpq-connect.html#LIBPQ-TCP-USER-TIMEOUT). `0` uses the operating system default. Default is `60000`, so with the defaults a connection to an unreachable database server fails after about one minute. |
| `MYSQL_AZURE`          | optional    | Must be set to `flexible` if Azure Database for MySQL Flexible Server is used, to use the necessary SSL certificate. See [Connect using mysql command-line client with TLS/SSL](https://learn.microsoft.com/en-us/azure/mysql/flexible-server/how-to-connect-tls-ssl#connect-using-mysql-command-line-client-with-tlsssl).
| `DJANGO_SECRET_KEY`    | mandatory   | A secret key for a particular Django installation. This is used to provide cryptographic signing, and should be set to a unique, unpredictable value with at least 50 characters, see [Django settings SECRET_KEY](https://docs.djangoproject.com/en/5.1/ref/settings/#secret-key).
| `FIELD_ENCRYPTION_KEY` | mandatory   | Key to encrypt fields like the JWT secret. See [Generating an Encryption Key](https://gitlab.com/lansharkconsulting/django/django-encrypted-model-fields#generating-an-encryption-key) how to generate the key. |
| `GUNICORN_WORKERS`     | optional   | Number of worker processes for the Gunicorn web server, see [Gunicorn documentation](https://gunicorn.org/design/#how-many-workers). Default is 3. |
| `GUNICORN_THREADS`     | optional   | Number of worker threads for the Gunicorn web server, default is 10. |
| `GUNICORN_LIMIT_REQUEST_FIELD_SIZE` | optional | Limits the allowed size of an HTTP request header field, default is 16380. |
| `LOGIN_THROTTLE_RATE`  | optional    | Maximum rate of password authentication requests per username, in the format `<number>/<second\|minute\|hour\|day>`. Default is `10/minute`. The rate is counted per backend process, because the cache is local to the process. When the rate is exceeded, that username is refused from every address, and successful logins count towards the rate as well. |
| `OIDC_AUTHORITY`       | mandatory   | The authority is a URL that hosts the OpenID configuration well-known endpoint.  |
| `OIDC_ISSUER`          | optional    | The expected issuer (`iss` claim) of the tokens. Default is the `issuer` of the OpenID configuration. Needs to be set if the backend reaches the OpenID Connect provider with another URL than the browser, see [OpenID Connect authentication](../integrations/oidc_authentication.md#issuer-validation). |
| `OIDC_CLIENT_ID`       | mandatory   | The client ID is the unique *Application (client) ID* assigned to your app by the OpenID Connect provider when the app was registered. |
| `OIDC_USERNAME`        | mandatory   | The claim that contains the username to find or create the user. |
| `OIDC_FIRST_NAME`      | mandatory   | The claim that contains the first name of the user. |
| `OIDC_LAST_NAME`       | mandatory   | The claim that contains the last name of the user. |
| `OIDC_FULL_NAME`       | mandatory   | The claim that contains the full name of the user. |
| `OIDC_EMAIL`           | mandatory   | The claim that contains the email address of the user. |
| `OIDC_GROUPS`          | optional    | The claim that contains the groups of the user. |
| `OIDC_LOGIN_ALLOWED_GROUPS` | optional | Comma separated list of groups whose members may log in with OpenID Connect, empty means no restriction. See [OpenID Connect authentication](../integrations/oidc_authentication.md#restricting-the-login-to-groups). |
| `EMAIL_BACKEND`        | optional    | Django backend used to send email, see [Django settings EMAIL_BACKEND](https://docs.djangoproject.com/en/5.1/ref/settings/#email-backend). Default is `django.core.mail.backends.smtp.EmailBackend`. |
| `EMAIL_HOST`           | optional    | Host of the SMTP server used to send email notifications. Default is `localhost`. Email notifications are only enabled when `EMAIL_HOST` or `EMAIL_PORT` is set. |
| `EMAIL_PORT`           | optional    | Port of the SMTP server. Default is `1025`. |
| `EMAIL_HOST_USER`      | optional    | Username used to authenticate against the SMTP server. Default is empty. |
| `EMAIL_HOST_PASSWORD`  | optional    | Password used to authenticate against the SMTP server. Default is empty. |
| `EMAIL_USE_TLS`        | optional    | `true`: use a TLS (secure) connection to the SMTP server, `false`: otherwise. Default is `false`. |
| `BACKGROUND_TASKS_TIME_ZONE` | optional | **Deprecated**, use `TIME_ZONE`. [IANA time zone](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones) of the hours and minutes of the background tasks in the `Settings` only, e.g. `Europe/Berlin`. It takes precedence over `TIME_ZONE`. The backend does not start if the value is not a valid time zone. See [Time zone of the background tasks](#time-zone-of-the-background-tasks). |
| `HUEY_STATS_MAX_EVENTS` | optional   | Number of events the background task statistics keep per queue. Every task writes one event per signal, so a low value lets a single import that enqueues a task per product push everything else out of the statistics. Default is `100000`. |
| `HUEY_TASK_MAX_RUNTIME_HOURS` | optional | Hours after which a running background task is considered stuck, for example because its worker thread is blocked on a dead database connection. The command `check_background_tasks`, which the Helm chart uses as liveness probe of the `background` container, exits with an error when a task has been running for longer. Set it above the longest regular runtime of a task, otherwise that task is killed by the restart before it can finish. Default is `12`. |
| `HUEY_WORKERS`         | optional    | Number of workers of the background tasks, each runs one task at a time with its own database connections. Raise it when many tasks wait in the queue, for example on an instance with many products, and allow the database more connections, see [Scaling the API](installation.md#scaling-the-api). Default is `3`. |
| `HUEY_WORKER_TYPE`     | optional    | `thread` or `process`. Worker threads share one CPU core, because Python runs only one thread at a time, so more threads hardly speed up CPU-bound tasks like the OSV scans. Worker processes use one core each, but each holds its own copy of the backend in memory, the cache of an OSV scan run is kept per process, and the limit of `OSV_MAX_THREADS` applies to each process. They also need more database connections, see [Scaling the API](installation.md#scaling-the-api). Default is `thread`. |
| `OSV_MAX_THREADS`      | optional    | Maximum number of concurrent connections per process used when fetching vulnerability data from `api.osv.dev`, shared by all OSV scans running at the same time in that process. With `HUEY_WORKER_TYPE` set to `process`, every worker process has its own limit, so the background tasks can open up to `HUEY_WORKERS * OSV_MAX_THREADS` connections, 96 with the defaults. Default is `32`. Lower it if the OSV API returns connection resets or SSL errors under load. |
| `OSV_SCAN_RETRIES`     | optional    | Number of retries of the automatic OSV scan of a product after a transient error, like a connection error, an HTTP status 429 or 5xx from `api.osv.dev` or a lost database connection. Default is `2`. |
| `OSV_SCAN_RETRY_DELAY` | optional    | Seconds before the first retry of the automatic OSV scan of a product, each further retry waits twice as long. Default is `300`. |
| `UPLOADED_FILES_S3_BUCKET` | optional | Bucket of an S3-compatible object storage in which the files of all uploads are kept, see [Uploaded files](../usage/uploaded_files.md). Default is empty, which means the files are not kept. |
| `UPLOADED_FILES_S3_ENDPOINT_URL` | optional | URL of the object storage. Default is empty, which means AWS S3 is used. |
| `UPLOADED_FILES_S3_REGION` | optional | Region name of the object storage, it is part of the signature of the requests. Default is `us-east-1`. |
| `UPLOADED_FILES_S3_ADDRESSING_STYLE` | optional | `path` if the bucket is part of the path of the URL, `virtual` if it is part of the host name, or `auto`. Most services other than AWS need `path`. Default is `auto`. |
| `UPLOADED_FILES_LOCAL_DIR` | optional | Directory in which a file is kept while its transfer to the object storage fails and is retried. It has to be on a volume that the `api` and the `background` containers share, see [Uploaded files](../usage/uploaded_files.md#when-the-storage-fails). Default is empty, which means a failed transfer is final. |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | optional | Credentials for the object storage. Not needed if the containers get them in another way supported by the AWS SDK, e.g. with an IAM role. |
| `OFFLINE_DATA_DIR`     | optional    | Directory from which the background tasks read the EPSS, exploit and license data instead of downloading it from the internet, see [Installations without internet access](#installations-without-internet-access). Default is empty, which means the data is downloaded. |
| `WEBHOOK_RETRY_DELAYS` | optional    | Seconds between delivery attempts of an outbound webhook and the steps of the endpoint backoff, separated by commas. The number of attempts is the count plus one. Default is `60,300,1800,7200,21600`. |
| `WEBHOOK_TIMEOUT` | optional    | Connect and read timeout of an outbound webhook request in seconds. Default is `10`. |
| `WEBHOOK_FAILURE_ALERT_THRESHOLD` | optional    | Consecutive failures of an outbound webhook before the alert is sent and before permanent failures pause the endpoint. Default is `5`. |
| `WEBHOOK_DELIVERY_RETENTION_DAYS` | optional    | Housekeeping deletes webhook deliveries older than this number of days. Default is `30`. |
| `WEBHOOK_ALLOWED_NETWORKS` | optional    | Comma separated CIDRs that outbound webhooks may reach although they are private. Webhooks to a host that resolves only into these networks may use http. Default is empty. |
| `TIME_ZONE`            | optional    | [IANA time zone](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones) of the server, e.g. `Asia/Ho_Chi_Minh`. Default is `CET`. Dates that the server calculates, like the day of the metrics or the expiry date of a risk acceptance, are in this time zone, as are the times in the exports to Excel and CSV and the hours of the background tasks, see [Time zone of the background tasks](#time-zone-of-the-background-tasks). The backend does not start if the value is not a valid time zone. |

#### Installations without internet access

The background tasks download [EPSS scores](../integrations/epss.md), [exploit information](../integrations/exploit_information.md) and [license data](../integrations/license_data.md) from the internet. When the backend cannot reach the internet, e.g. in an air-gapped environment, a job outside of SecObserve can download these files into a directory, which is mounted into the backend container. Its path is set in `OFFLINE_DATA_DIR`. If it is set, all this data is read from this directory and nothing of it is downloaded. A missing file lets the respective background task fail. [OSV scans](../integrations/osv_scan.md) and [VulnerableCode scans](../integrations/vulnerablecode_scan.md) are not covered, they still need to reach `api.osv.dev` or the VulnerableCode server.

| File in `OFFLINE_DATA_DIR`           | Source |
|--------------------------------------|--------|
| `epss_scores-current.csv.gz`         | `https://epss.cyentia.com/epss_scores-current.csv.gz` |
| `cvss-bt.csv`                        | `https://github.com/t0sche/cvss-bt/releases/latest/download/cvss-bt.csv` |
| `licenses.json`                      | `https://raw.githubusercontent.com/spdx/license-list-data/refs/heads/main/json/licenses.json` |
| `scancode-licensedb/index.json`      | `https://scancode-licensedb.aboutcode.org/index.json` |
| `scancode-licensedb/<license>.json`  | `https://scancode-licensedb.aboutcode.org/<license>.json`, one file for each entry of `index.json` |
| `choosealicense.tar.gz`              | `https://codeload.github.com/github/choosealicense.com/tar.gz/refs/heads/gh-pages` |

An example script to fill the directory, which needs `curl` and `jq`:

```bash
#!/bin/sh
set -e
cd /data/secobserve

# Downloads into a temporary file first, so that SecObserve never reads a partially downloaded file
download() {
    curl -fsSL -o "$1.tmp" "$2" && mv "$1.tmp" "$1"
}

download epss_scores-current.csv.gz https://epss.cyentia.com/epss_scores-current.csv.gz
download cvss-bt.csv https://github.com/t0sche/cvss-bt/releases/latest/download/cvss-bt.csv
download licenses.json https://raw.githubusercontent.com/spdx/license-list-data/refs/heads/main/json/licenses.json
download choosealicense.tar.gz https://codeload.github.com/github/choosealicense.com/tar.gz/refs/heads/gh-pages

mkdir -p scancode-licensedb
download scancode-licensedb/index.json https://scancode-licensedb.aboutcode.org/index.json
# Only plain file names, so that a broken or tampered index.json cannot write outside of the directory
jq -r '.[] | .json // (.license_key + ".json") | select(test("^[A-Za-z0-9][A-Za-z0-9._+-]*$"))' \
    scancode-licensedb/index.json | while read -r file; do
    # A missing detail file only fails the enrichment of the respective license
    download "scancode-licensedb/$file" "https://scancode-licensedb.aboutcode.org/$file" || echo "Skipped $file" >&2
done
```

The data upstream changes daily, so the job should run every day, finished before the background tasks start that import the data. With the Helm chart, the directory can be mounted with `backend.volumes` and `backend.volumeMounts`, and `OFFLINE_DATA_DIR` is set in `backend.env`.

#### Frontend

| Environment variable            | Optionality | Description |
|---------------------------------|:-----------:|-------------|
| `API_BASE_URL`                  | mandatory   | URL where to find the backend API, e.g. `https:\\secobserve-backend.example.com/api`. |
| `OIDC_ENABLE`                   | mandatory   | `true`: OpenID Connect authentication is active, `false`: otherwise. |
| `OIDC_AUTHORITY`                | mandatory   | The authority is a URL that hosts the OpenID Connect configuration well-known endpoint. |
| `OIDC_CLIENT_ID`                | mandatory   | The client ID is the unique *Application (client) ID* assigned to your app by the OpenID Connect provider when the app was registered. |
| `OIDC_REDIRECT_URI`             | mandatory   | The redirect URI is the URI the identity provider will send the security tokens back to. To be set with the URL of the frontend. |
| `OIDC_POST_LOGOUT_REDIRECT_URI` | mandatory   | The post logout redirect URI is the URI that will be called after logout. To be set with the URL of the frontend. |
| `OIDC_SCOPE`                    | optional    | OpenID Connect (OIDC) scopes are used by an application during authentication to authorize access to a user's details, like name or email. If the variable is not set, the standard scopes `openid profile email` will be used. |
| `OIDC_PROMPT`                   | optional    | The prompt parameter allows to request specific interactions with the user during the authentication process, values can be `none`, `login`, `consent` and `select_account`. Default is not to set the prompt parameter. |

All the `OIDC_*` environment variables are needed for technical reasons. If `OIDC_ENABLE` is set to `false`, the other `OIDC_*` environment variables can be set to `dummy` or something similar.

More about the configuration for different OpenID Connect providers can be found in [OpenID Connect authentication](../integrations/oidc_authentication.md).

## Administration in SecObserve

Other parts of the configuration are done in the administration interface of SecObserve under `Settings`, which can only be accessed by users with the role `Superuser`.

![Settings](../assets/images/screenshot_settings.png)

The entries shall be checked and adjusted if necessary after installing SecObserve.

#### Time zone of the background tasks

The hours and minutes of the background tasks in the section `Background tasks` are in UTC, unless the environment variable `TIME_ZONE` is set. Without `TIME_ZONE` they stay in UTC and do not follow its default `CET`, so the schedules of existing installations don't move. The settings show the time zone that is used.

> **Deprecation notice**
>
> `BACKGROUND_TASKS_TIME_ZONE` sets the time zone of the background tasks only and takes precedence over `TIME_ZONE`. It is deprecated and will be removed in a later version, use `TIME_ZONE` instead.

The stored hours are not converted when the time zone is changed, so after the change the tasks run at the same hour on the clock of the new time zone. To change the time zone:

1. Set `TIME_ZONE`, e.g. to `Asia/Ho_Chi_Minh`. It is the time zone of the server as well.
2. If a task shall keep running at the same time as before, adapt its hour in the section `Background tasks`. For example the EPSS import, which runs at 03:00 UTC by default, has to be set to 10:00 in `Asia/Ho_Chi_Minh` (UTC+7).
3. Restart the backend, like for every change in the section `Background tasks`.

In a time zone with daylight saving time, a task that is scheduled in the hour that is skipped in spring does not run on that day, and a task in the hour that is repeated in autumn runs twice.

#### Formats

The section `Formats` defines the format that is used to display dates and times in the frontend.

| Setting | Description |
|---------|-------------|
| `Date format` | `Browser locale`: the locale of the browser (default), `ISO 8601`: `2024-12-31 23:59:59`, `UK`: `31/12/2024, 23:59:59`, `US`: `12/31/2024, 11:59:59 PM`, `Dotted`: `31.12.2024, 23:59:59`. |

A change of the date format takes effect for other users after a reload of the frontend.

#### Notifications

The settings of the section `Notifications` are described in more detail in [Notifications](../usage/notifications.md) and [Notification channels](../integrations/notifications.md).

| Setting | Description |
|---------|-------------|
| `Base URL frontend` | Base URL of the frontend, used to set links in notifications correctly. |
| `Email from` | From address for sending email notifications. If it is not set, no email notifications are sent at all. |
| `Comma separated email addresses to send exception notifications` | Email addresses that are notified when an exception occurs. |
| `MS Teams webhook to send exception notifications` | Webhook URL of the Microsoft Teams channel that is notified when an exception occurs. |
| `Slack webhook to send exception notifications` | Webhook URL of the Slack channel that is notified when an exception occurs. |
| `Exception rate limit` | Timedelta in seconds when to send the same exception the next time. Default is 3600 seconds. |
| `Comma separated email to addresses to send observation title notifications` | Email addresses that are notified about new or changed observation titles. |
| `Webhook URL to send observation title notifications to MS Teams` | Webhook URL of the Microsoft Teams channel that is notified about new or changed observation titles. |
| `Webhook URL to send observation title notifications to Slack` | Webhook URL of the Slack channel that is notified about new or changed observation titles. |
| `Minimum severity for observation title notifications` | An observation title is notified when an observation has at least this severity. |
| `Statuses for observation title notifications` | An observation title is notified when an observation has one of these statuses. If the list is empty, the 3 active statuses `Open`, `Affected` and `In review` are used. |
| `Minimum priority for observation title notifications` | An observation title is notified when an observation has at least this priority. |
| `Parser type for observation title notifications` | An observation title is notified when the parser used for the observation has this type. |
| `Email all users who are added as members` | Every user who is added as member to a product or product group gets an email, without opting in for it in their [notification settings](../usage/notifications.md#the-settings). Switched off by default. |

!!! note

    At least one of the 4 attributes for observation title notifications has to be set, otherwise no notifications for observation titles are sent.
