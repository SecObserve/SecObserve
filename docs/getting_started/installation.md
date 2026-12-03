# Installation

!!! warning

    Both provided installation options serve as templates for productive use only. Even though they can run *out of the box*, they will need proper configuration for the requirements of the environment they will be installed in. This includes additional hardening and security measures.


## Docker Compose

SecObserve provides 2 Docker Compose files as templates for productive use in the folder `docker-compose`: [`docker-compose-prod-postgres.yml`](https://github.com/SecObserve/SecObserve/blob/main/docker-compose/docker-compose-prod-postgres.yml) and [`docker-compose-prod-mysql.yml`](https://github.com/SecObserve/SecObserve/blob/main/docker-compose/docker-compose-prod-mysql.yml). Both start [Traefik](https://doc.traefik.io/traefik/v3.0/) as an edge router as well as the SecObserve frontend and backend plus a database (either PostgreSQL or MySQL).

Without any changes to the Docker Compose file, 3 URL's are available:

* **Frontend**: [http://secobserve.localhost](http://secobserve.localhost)
* **Backend**: [http://secobserve-backend.localhost](http://secobserve-backend.localhost) (base URL)
* **Traefik**: [http://traefik.localhost](http://traefik.localhost) (dashboard)


```include {language=yaml title="docker-compose-prod-postgres.yml"}
docker-compose/docker-compose-prod-postgres.yml
```

#### Configuration for Traefik

* The Traefik dashboard should either be configured with authentication or disabled, see [The Dashboard](https://doc.traefik.io/traefik/v3.0/operations/dashboard/).
* Encrypted communiction should be configured for frontend and backend. Traefik supports given certificates and automatic configuration with Let's Encrypt, see [HTTPS & TLS](https://doc.traefik.io/traefik/v3.0/https/overview/).

#### Configuration for SecObserve

The Docker Compose file sets default values for the SecObserve configuration, so that the containers can run out of the box. All default values can be overriden, by setting respective environment variables in the shell before starting Docker Compose. To avoid name collisions, the environment variables in the shell need to have a `SO_` prefix in front of the name as it is stated in [Configuration](configuration.md).

Some values should be changed for productive use, to avoid using the default values for secrets:

* `SO_ADMIN_PASSWORD`
* `SO_DATABASE_PASSWORD`
* `SO_DJANGO_SECRET_KEY`
* `SO_FIELD_ENCRYPTION_KEY`

#### Startup

* The database structure is initialized with the first start of the backend container.
* The URLs for frontend and backend are available after approximately 30 seconds, after the healthcheck of the containers has been running for the first time.

## Kubernetes

SecObserve provides a Helm chart as a template for productive use. Resource and bundled PostgreSQL names are derived from the Helm release name. With the default values, the frontend is accessible at [https://secobserve.dev/](https://secobserve.dev/).

#### Database

With `postgresql.enabled: true` (the default), the chart deploys a single PostgreSQL instance with the official [`postgres`](https://hub.docker.com/_/postgres) Docker image. It has no replication and no backups, so it is fine to test the Kubernetes installation, but not suitable for production use. A productive environment should use a database installed with an operator like [CloudNativePG](https://cloudnative-pg.io/) or a managed service of a cloud provider.

The password of the database user is generated on the first installation and kept in the Secret `<release>-postgresql`, unless `postgresql.auth.password` or `postgresql.auth.existingSecret` with `postgresql.auth.secretKeys.userPasswordKey` is configured. The backend uses the same Secret. `helm uninstall` keeps the Secret, like the PersistentVolumeClaim `pgdata-<release>-postgresql-0` of the database, so a reinstallation with the same release name still has the matching password. Delete both to start with an empty database.

Tools that render the chart with `helm template`, like Argo CD, can't read the existing Secret and would generate a new password with every sync. Configure `postgresql.auth.password` or `postgresql.auth.existingSecret` for them.

!!! warning "Upgrading from chart version 1.x"
    Chart versions before 2.0.0 used Bitnami's PostgreSQL chart. Its data volume can't be used by the new database, because the data path and the user ID differ. Dump the database with `pg_dump` before the upgrade, delete the old StatefulSet `<release>-postgresql`, upgrade with `helm upgrade --no-hooks` and restore the dump into the new database afterwards. Then run `helm upgrade` again without `--no-hooks` and restart the SecObserve Pods, so the database migrations are applied to the restored data. Without `--no-hooks`, the first upgrade of the `ha` architecture would hang, because its `init` Job runs before the upgrade and waits for the database, which is only created by the upgrade. The new database gets a new PersistentVolumeClaim, the old one `data-<release>-postgresql-0` is kept. Delete it only after checking that the restored data is complete. The generated password of the Bitnami Secret is reused.

For an external database, disable the bundled database and provide the connection and password Secret explicitly:

```yaml
postgresql:
  enabled: false

database:
  host: postgres.example.internal
  port: 5432
  name: secobserve
  username: secobserve
  passwordSecret:
    name: secobserve-database
    key: password
```

For a [CloudNativePG](https://cloudnative-pg.io/) cluster named `secobserve-db`, use its read-write Service and the Secret it generates for the application user:

```yaml
postgresql:
  enabled: false

database:
  host: secobserve-db-rw
  name: app
  username: app
  passwordSecret:
    name: secobserve-db-app
    key: password
```

#### Secrets

Three values are read from a Secret, which has to be created manually before installing the chart:

* `ADMIN_PASSWORD`
* `DJANGO_SECRET_KEY`
* `FIELD_ENCRYPTION_KEY`

The command to setup the secret can look like this:

```
kubectl create secret generic my-release-secobserve-secrets \
    --namespace ... \
    --from-literal=password='...' \
    --from-literal=django_secret_key='...' \
    --from-literal=field_encryption_key='...'
```

See [Configuration](configuration.md#backend) for more information how to set these values.

The example uses the release name `my-release`. For a release named `secobserve`, the generated Secret name remains `secobserve-secrets`. Set `backend.existingSecret` to use a different name.

#### Background tasks

With the default `architecture: single`, all roles run in one Pod and the chart supports exactly one application replica.

Set `architecture: ha` to run the backend roles as separate workloads instead: an `init` Job for migrations, admin user, parsers and licenses, a scalable `api` Deployment, a `background` Deployment for the Huey consumer, and a separate `frontend` Deployment. Scale the API with `backend.api.replicaCount` and the frontend with `frontend.replicaCount`.

With an external database that exists before `helm install`, the `init` Job runs before the other resources, so `helm install --wait` works. With the bundled PostgreSQL chart it runs after them, so install the `ha` architecture without `--wait`.

`backend.background.replicaCount` is limited to 1. The Huey scheduler is enabled on every consumer and the flushes on consumer startup clear the locks and in-flight entries of the whole queue, so a second consumer would enqueue periodic tasks twice and reset the state of the first one. For the same reason the `background` Deployment uses the `Recreate` strategy.

The `background` container has a liveness probe that restarts it when a task has been running for longer than [`HUEY_TASK_MAX_RUNTIME_HOURS`](configuration.md#backend), because a worker thread that is blocked forever keeps the lock of its task and all later runs of the task are skipped. The restart runs the startup flushes, which release the locks and mark the interrupted periodic tasks as failed. Tasks that other worker threads are running at that moment are lost and run again at their next schedule. When the probe can't reach the database, it passes, because a restart doesn't help then. Configure the probe with `backend.background.livenessProbe.*` or disable it with `backend.background.livenessProbe.enabled=false`. The `single` architecture has no such probe, because the consumer shares its container with the API.

For SQLite installations the queue is persisted in a dedicated PersistentVolumeClaim. Configure `huey.persistence.existingClaim` to reuse a claim or `huey.persistence.storageClass` to select a storage class. The PersistentVolumeClaim is not created for `architecture: ha`, which requires PostgreSQL or MySQL.

#### Scaling the API

Two limits are shared by all API replicas and should be checked before raising `backend.api.replicaCount`.

**Database connections.** `CONN_MAX_AGE` is not configured, so connections are opened per request rather than held open. At peak an API replica can still use up to `GUNICORN_WORKERS * GUNICORN_THREADS` connections, which is 30 with the defaults of 3 and 10, see [Configuration](configuration.md#backend). The bundled PostgreSQL allows 100 connections by default, so raise `max_connections` through `postgresql.extraArgs` (e.g. `["-c", "max_connections=200"]`), or lower `GUNICORN_THREADS`, before running more than three API replicas. The Huey consumer needs about `2 * HUEY_WORKERS` connections on top of that, 6 with the default of 3: each worker keeps its connection to the queue open and opens another one for the task it runs. The scheduler and the statistics of the background tasks add one connection each. With `HUEY_WORKER_TYPE` set to `process`, every worker process and the scheduler process write the statistics through a connection of their own, so the consumer needs about `3 * HUEY_WORKERS + 3` connections, 12 with the default of 3.

**Rate limiting.** SecObserve uses the Django in-memory cache, which is local to each Gunicorn worker process. The rate limits of the REST API are therefore counted per process, not per installation: the effective limit is `replicas * GUNICORN_WORKERS` times the configured rate. This already applies to a single Pod and is not specific to `architecture: ha`.
