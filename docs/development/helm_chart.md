# Helm chart

The Helm chart in the folder `charts/secobserve` can be tested locally in a [kind](https://kind.sigs.k8s.io/) cluster. All commands are run from the root of the repository.

## Prerequisites

* [Docker](https://docs.docker.com/get-docker/)
* [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation)
* [kubectl](https://kubernetes.io/docs/tasks/tools/)
* [Helm](https://helm.sh/docs/intro/install/)
* The [helm-unittest](https://github.com/helm-unittest/helm-unittest) plugin, installed with:

    ```bash
    ./charts/secobserve/tests/install-helm-unittest.sh
    ```

## Static checks

```bash
./charts/secobserve/tests/test-chart.sh
```

runs `helm lint`, renders the chart with different values and runs the unit tests in `charts/secobserve/tests`. The same script runs in the GitHub workflow `check_helm_chart.yml`.

The `README.md` of the chart is generated from `values.yaml` and `README.md.gotmpl` with [helm-docs](https://github.com/norwoodj/helm-docs). After changing one of them, regenerate it with:

```bash
docker run --rm -v "$PWD/charts/secobserve:/helm-docs" -u "$(id -u):$(id -g)" jnorwood/helm-docs:v1.14.2
```

## Step 1: Create a cluster

```bash
kind create cluster --name secobserve
kubectl create namespace so
```

`kind` switches the current `kubectl` context to the new cluster `kind-secobserve`.

The chart doesn't create the Secret with the admin password, the Django secret key and the field encryption key. Create it with the name the chart expects for the release `so`:

```bash
kubectl -n so create secret generic so-secobserve-secrets \
  --from-literal=password=Admin-Test-123 \
  --from-literal=django_secret_key=$(openssl rand -hex 32) \
  --from-literal=field_encryption_key=$(python3 -c 'import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())')
```

## Step 2: Values for localhost

With the default values, the frontend calls the API at `https://secobserve.dev/api` and the backend only accepts requests from that origin. To use the application on `localhost`, create a file `local.yaml` in the root of the repository (it is ignored by git):

```yaml
frontend:
  env:
    - { name: API_BASE_URL, value: http://localhost:5000/api }
    - { name: OIDC_ENABLE, value: "false" }
    - { name: OIDC_AUTHORITY, value: dummy }
    - { name: OIDC_CLIENT_ID, value: dummy }
    - { name: OIDC_REDIRECT_URI, value: http://localhost:3000 }
    - { name: OIDC_POST_LOGOUT_REDIRECT_URI, value: http://localhost:3000 }
backend:
  env:
    - { name: ADMIN_USER, value: admin }
    - { name: ADMIN_EMAIL, value: admin@example.com }
    - { name: ALLOWED_HOSTS, value: localhost }
    - { name: CORS_ALLOWED_ORIGINS, value: http://localhost:3000 }
ingress:
  enabled: false
```

Helm replaces lists as a whole, so `frontend.env` and `backend.env` have to contain all variables, not only the changed ones.

## Step 3: Install the chart

```bash
helm install so charts/secobserve -n so -f local.yaml
kubectl -n so rollout status sts/so-postgresql
kubectl -n so rollout status sts/so-secobserve-sts
```

The first start takes a few minutes, because the images are pulled and the database migrations are applied.

## Step 4: Access the frontend

```bash
kubectl -n so port-forward svc/so-secobserve-svc 3000 5000
```

Open [http://localhost:3000](http://localhost:3000) and log in with the user `admin` and the password `Admin-Test-123`. Both ports have to be forwarded, because the browser calls the API on port 5000 directly.

With `architecture: ha`, the frontend and the API have their own Services, so forward them separately:

```bash
kubectl -n so port-forward svc/so-secobserve-frontend-svc 3000 &
kubectl -n so port-forward svc/so-secobserve-backend-svc 5000
```

## Useful checks

Version and user of the bundled PostgreSQL database:

```bash
kubectl -n so exec so-postgresql-0 -- sh -c 'id; psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "select version()"'
```

If neither `postgresql.auth.password` nor `postgresql.auth.existingSecret` is set, the chart generates a random database password and stores it in the Secret `so-postgresql`. PostgreSQL takes the password only when the database is created for the first time. If an upgrade generated a new password, SecObserve would use the new one, but the database would still expect the old one, and SecObserve couldn't connect anymore. To check that the password stays the same, print it before and after an upgrade:

```bash
kubectl -n so get secret so-postgresql -o jsonpath='{.data.password}'; echo
helm upgrade so charts/secobserve -n so -f local.yaml
kubectl -n so get secret so-postgresql -o jsonpath='{.data.password}'; echo
```

Both commands must print the same value. The value is base64-encoded, which doesn't matter for the comparison.

Logs of the backend:

```bash
kubectl -n so logs so-secobserve-sts-0 -c backend
```

## Testing the upgrade from chart version 1.x

Chart versions before 2.0.0 used Bitnami's PostgreSQL chart, whose data can't be used by the bundled database of the current chart, see [Installation](../getting_started/installation.md#database). To test the migration, start with a cluster from step 1 and install the last 1.x version instead of the local chart:

```bash
helm install so oci://ghcr.io/secobserve/charts/secobserve --version 1.3.9 -n so -f local.yaml
kubectl -n so rollout status sts/so-postgresql
kubectl -n so rollout status sts/so-secobserve-sts
```

Create some data, e.g. a product in the frontend. Then dump the database, remove the Bitnami database and upgrade to the local chart:

```bash
kubectl -n so exec so-postgresql-0 -- sh -c 'PGPASSWORD="$(cat "$POSTGRES_PASSWORD_FILE")" pg_dump --clean --if-exists -U "$POSTGRES_USER" "$POSTGRES_DATABASE"' > secobserve.sql
kubectl -n so delete statefulset so-postgresql
helm upgrade so charts/secobserve -n so -f local.yaml --no-hooks
kubectl -n so rollout status sts/so-postgresql
```

`--no-hooks` skips the `init` Job of the `ha` architecture, which would otherwise wait for the database before the upgrade creates it. The new database uses the new PersistentVolumeClaim `pgdata-so-postgresql-0`. The old one `data-so-postgresql-0` is kept, so the data is still there if the dump is incomplete.

Restore the dump, upgrade again with the hooks to apply the migrations with `ha`, and restart SecObserve, so it works with the restored data:

```bash
kubectl -n so exec -i so-postgresql-0 -- sh -c 'psql -q -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < secobserve.sql
helm upgrade so charts/secobserve -n so -f local.yaml
kubectl -n so delete pod so-secobserve-sts-0
kubectl -n so rollout status sts/so-secobserve-sts
```

The data created with version 1.x is shown in the frontend again. Only then delete the PersistentVolumeClaim of the Bitnami database:

```bash
kubectl -n so delete pvc data-so-postgresql-0
```

## Clean up

```bash
kind delete cluster --name secobserve
```
