# secobserve

## Installing the chart

The chart can be installed from the OCI repository using `helm install secobserve --version 2.0.1 oci://ghcr.io/SecObserve/charts/secobserve`.

The chart is signed with [cosign](https://docs.sigstore.dev/cosign/). The signature can be verified with:

```bash
cosign verify ghcr.io/secobserve/charts/secobserve:2.0.1 \
  --certificate-identity-regexp '^https://github.com/SecObserve/SecObserve/\.github/workflows/release_helm_chart\.yaml@' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

![Version: 2.0.1](https://img.shields.io/badge/Version-2.0.1-informational?style=flat-square) ![Type: application](https://img.shields.io/badge/Type-application-informational?style=flat-square) ![AppVersion: 1.69.0](https://img.shields.io/badge/AppVersion-1.69.0-informational?style=flat-square)

A Helm chart to deploy SecObserve, an open-source vulnerability and license management system
designed for software development teams and cloud-native environments.

SecObserve helps teams identify, manage, and remediate security vulnerabilities and license compliance issues
across their software projects, enhancing visibility and improving DevSecOps workflows.

**Homepage:** <https://github.com/SecObserve/SecObserve>

## Maintainers

| Name | Email | Url |
| ---- | ------ | --- |
| SecObserve community |  |  |

## Source Code

* <https://github.com/SecObserve/SecObserve>

## Operational notes

With the default `architecture: single`, all roles run in one Pod and the chart supports exactly one application replica. The Huey queue of a SQLite installation is persisted in a dedicated PersistentVolumeClaim.

Set `architecture: ha` to split the backend into separate workloads: an `init` Job, a scalable `api` Deployment, a `background` Deployment running the Huey consumer, and a separate `frontend` Deployment. `backend.background.replicaCount` is limited to 1, because the Huey scheduler is enabled on every consumer and the flushes on consumer startup clear the locks and in-flight entries of the whole queue. The PersistentVolumeClaim is not created for this architecture.

With an external database (`postgresql.enabled=false`) that already exists before `helm install`, the `init` Job runs before the other resources, so `helm install --wait` works. With the bundled PostgreSQL database it runs after them, because the database is created by the install itself, so install the `ha` architecture without `--wait`.

The `background` container has a liveness probe that restarts it when a task has been running for longer than `HUEY_TASK_MAX_RUNTIME_HOURS` (default 12), for example because its worker thread is blocked on a dead database connection. Set `HUEY_TASK_MAX_RUNTIME_HOURS` in `backend.env` above the longest regular runtime of a task, or disable the probe with `backend.background.livenessProbe.enabled=false`. The `single` architecture has no such probe, because the consumer shares its container with the API.

Application and bundled PostgreSQL resource names are derived from the Helm release name. External databases can be configured through `database.*` values with `postgresql.enabled=false`.

## Values

<h3>Pod</h3>
<table>
	<thead>
		<th>Key</th>
		<th>Type</th>
		<th>Default</th>
		<th>Description</th>
	</thead>
	<tbody>
		<tr>
			<td>affinity</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>Sets the affinity for the secobserve pod For more information on affinity, see https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/#affinity-and-anti-affinity</td>
		</tr>
		<tr>
			<td>extraInitContainers</td>
			<td>list</td>
			<td><pre lang="json">
[]
</pre>
</td>
			<td>additional init containers to add to the SecObserve Pod</td>
		</tr>
		<tr>
			<td>hostAliases</td>
			<td>list</td>
			<td><pre lang="json">
[]
</pre>
</td>
			<td>entries added to /etc/hosts of every Pod</td>
		</tr>
		<tr>
			<td>imagePullSecrets</td>
			<td>list</td>
			<td><pre lang="json">
[]
</pre>
</td>
			<td>secrets used to pull images from private registries</td>
		</tr>
		<tr>
			<td>labels</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>additional labels to add to the SecObserve Pod</td>
		</tr>
		<tr>
			<td>nodeSelector</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>Node labels to select for secobserve pod assignment</td>
		</tr>
		<tr>
			<td>podAnnotations</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>annotations to add to the SecObserve Pod</td>
		</tr>
		<tr>
			<td>podDisruptionBudget.enabled</td>
			<td>bool</td>
			<td><pre lang="json">
false
</pre>
</td>
			<td>create a PodDisruptionBudget for the api and frontend Deployments, only used when architecture is ha</td>
		</tr>
		<tr>
			<td>podDisruptionBudget.maxUnavailable</td>
			<td>int</td>
			<td><pre lang="json">
1
</pre>
</td>
			<td>maximum number of unavailable Pods of each Deployment</td>
		</tr>
		<tr>
			<td>replicaCount</td>
			<td>int</td>
			<td><pre lang="json">
1
</pre>
</td>
			<td>number of replicas to deploy</td>
		</tr>
		<tr>
			<td>securityContext</td>
			<td>object</td>
			<td><pre lang="json">
{
  "enabled": true,
  "fsGroup": 1001,
  "fsGroupChangePolicy": "OnRootMismatch"
}
</pre>
</td>
			<td>securityContext to use for the pod</td>
		</tr>
		<tr>
			<td>tolerations</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>Toleration labels for pod assignment</td>
		</tr>
		<tr>
			<td>topologySpreadConstraints</td>
			<td>list</td>
			<td><pre lang="json">
[]
</pre>
</td>
			<td>topology spread constraints for every Pod; add app.kubernetes.io/component to matchLabelKeys to spread each component on its own</td>
		</tr>
	</tbody>
</table>
<h3>General</h3>
<table>
	<thead>
		<th>Key</th>
		<th>Type</th>
		<th>Default</th>
		<th>Description</th>
	</thead>
	<tbody>
		<tr>
			<td>architecture</td>
			<td>string</td>
			<td><pre lang="json">
"single"
</pre>
</td>
			<td>deployment architecture (`single` for one Pod running all roles, `ha` for separate init, api, background and frontend workloads)</td>
		</tr>
		<tr>
			<td>fullnameOverride</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>fully override generated resource names</td>
		</tr>
		<tr>
			<td>nameOverride</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>override the chart name used in resource names</td>
		</tr>
	</tbody>
</table>
<h3>Backend</h3>
<table>
	<thead>
		<th>Key</th>
		<th>Type</th>
		<th>Default</th>
		<th>Description</th>
	</thead>
	<tbody>
		<tr>
			<td>backend.api.replicaCount</td>
			<td>int</td>
			<td><pre lang="json">
2
</pre>
</td>
			<td>number of API replicas, only used when `architecture` is `ha`</td>
		</tr>
		<tr>
			<td>backend.api.resources</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>resource requirements of the api containers, only used when architecture is ha; backend.resources when empty</td>
		</tr>
		<tr>
			<td>backend.background.livenessProbe.enabled</td>
			<td>bool</td>
			<td><pre lang="json">
true
</pre>
</td>
			<td>restart the background container when a task has been running for longer than `HUEY_TASK_MAX_RUNTIME_HOURS`, only used when `architecture` is `ha`</td>
		</tr>
		<tr>
			<td>backend.background.livenessProbe.failureThreshold</td>
			<td>int</td>
			<td><pre lang="json">
2
</pre>
</td>
			<td>number of consecutive failed probes before the container is restarted</td>
		</tr>
		<tr>
			<td>backend.background.livenessProbe.initialDelaySeconds</td>
			<td>int</td>
			<td><pre lang="json">
300
</pre>
</td>
			<td>seconds after the container has started before the first probe</td>
		</tr>
		<tr>
			<td>backend.background.livenessProbe.periodSeconds</td>
			<td>int</td>
			<td><pre lang="json">
300
</pre>
</td>
			<td>seconds between two probes</td>
		</tr>
		<tr>
			<td>backend.background.livenessProbe.timeoutSeconds</td>
			<td>int</td>
			<td><pre lang="json">
60
</pre>
</td>
			<td>seconds after which a probe counts as failed</td>
		</tr>
		<tr>
			<td>backend.background.replicaCount</td>
			<td>int</td>
			<td><pre lang="json">
1
</pre>
</td>
			<td>number of background replicas, only used when `architecture` is `ha`. Pinned to 1: the Huey scheduler is always enabled and the startup flushes clear the locks of the whole queue, so a second consumer is not safe yet.</td>
		</tr>
		<tr>
			<td>backend.background.resources</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>resource requirements of the background containers, only used when architecture is ha; backend.resources when empty</td>
		</tr>
		<tr>
			<td>backend.env[0]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "ADMIN_USER",
  "value": "admin"
}
</pre>
</td>
			<td>admin user name</td>
		</tr>
		<tr>
			<td>backend.env[10]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_FULL_NAME",
  "value": "preferred_username"
}
</pre>
</td>
			<td>OIDC full name</td>
		</tr>
		<tr>
			<td>backend.env[11]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_EMAIL",
  "value": "email"
}
</pre>
</td>
			<td>OIDC email address</td>
		</tr>
		<tr>
			<td>backend.env[12]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_GROUPS",
  "value": "groups"
}
</pre>
</td>
			<td>OIDC groups</td>
		</tr>
		<tr>
			<td>backend.env[1]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "ADMIN_EMAIL",
  "value": "admin@admin.com"
}
</pre>
</td>
			<td>admin email address</td>
		</tr>
		<tr>
			<td>backend.env[2]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "ALLOWED_HOSTS",
  "value": "secobserve.dev"
}
</pre>
</td>
			<td>allowed hosts</td>
		</tr>
		<tr>
			<td>backend.env[3]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "CORS_ALLOWED_ORIGINS",
  "value": "https://secobserve.dev"
}
</pre>
</td>
			<td>CORS allowed origins</td>
		</tr>
		<tr>
			<td>backend.env[4]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_AUTHORITY",
  "value": "https://oidc.secobserve.dev"
}
</pre>
</td>
			<td>admin OIDC authority</td>
		</tr>
		<tr>
			<td>backend.env[5]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_ISSUER",
  "value": ""
}
</pre>
</td>
			<td>OIDC issuer, optional, default is the issuer of the OpenID configuration</td>
		</tr>
		<tr>
			<td>backend.env[6]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_CLIENT_ID",
  "value": "secobserve"
}
</pre>
</td>
			<td>OIDC client id</td>
		</tr>
		<tr>
			<td>backend.env[7]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_USERNAME",
  "value": "preferred_username"
}
</pre>
</td>
			<td>OIDC user name</td>
		</tr>
		<tr>
			<td>backend.env[8]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_FIRST_NAME",
  "value": "given_name"
}
</pre>
</td>
			<td>OIDC first name</td>
		</tr>
		<tr>
			<td>backend.env[9]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_LAST_NAME",
  "value": "family_name"
}
</pre>
</td>
			<td>OIDC last name</td>
		</tr>
		<tr>
			<td>backend.existingSecret</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>existing Secret containing the admin password, Django secret key and field encryption key</td>
		</tr>
		<tr>
			<td>backend.image</td>
			<td>object</td>
			<td><pre lang="json">
{
  "digest": "",
  "pullPolicy": "IfNotPresent",
  "registry": "ghcr.io",
  "repository": "secobserve/secobserve-backend",
  "tag": null
}
</pre>
</td>
			<td>image registry</td>
		</tr>
		<tr>
			<td>backend.image.digest</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>image digest; takes precedence over tag when set</td>
		</tr>
		<tr>
			<td>backend.image.pullPolicy</td>
			<td>string</td>
			<td><pre lang="json">
"IfNotPresent"
</pre>
</td>
			<td>image pull policy</td>
		</tr>
		<tr>
			<td>backend.image.repository</td>
			<td>string</td>
			<td><pre lang="json">
"secobserve/secobserve-backend"
</pre>
</td>
			<td>image repository</td>
		</tr>
		<tr>
			<td>backend.image.tag</td>
			<td>string</td>
			<td><pre lang="json">
null
</pre>
</td>
			<td>image tag (uses appVersion value of Chart.yaml if not specified)</td>
		</tr>
		<tr>
			<td>backend.init.backoffLimit</td>
			<td>int</td>
			<td><pre lang="json">
6
</pre>
</td>
			<td>number of retries for the init Job, only used when `architecture` is `ha`</td>
		</tr>
		<tr>
			<td>backend.init.resources</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>resource requirements of the init Job container, only used when architecture is ha; backend.resources when empty</td>
		</tr>
		<tr>
			<td>backend.resources</td>
			<td>object</td>
			<td><pre lang="json">
{
  "limits": {
    "cpu": "1000m",
    "memory": "1500Mi"
  },
  "requests": {
    "cpu": "1000m",
    "memory": "1500Mi"
  }
}
</pre>
</td>
			<td>resource requirements and limits</td>
		</tr>
		<tr>
			<td>backend.secretKeys.adminPassword</td>
			<td>string</td>
			<td><pre lang="json">
"password"
</pre>
</td>
			<td>key containing the initial admin password</td>
		</tr>
		<tr>
			<td>backend.secretKeys.djangoSecretKey</td>
			<td>string</td>
			<td><pre lang="json">
"django_secret_key"
</pre>
</td>
			<td>key containing the Django secret key</td>
		</tr>
		<tr>
			<td>backend.secretKeys.fieldEncryptionKey</td>
			<td>string</td>
			<td><pre lang="json">
"field_encryption_key"
</pre>
</td>
			<td>key containing the field encryption key</td>
		</tr>
		<tr>
			<td>backend.securityContext</td>
			<td>object</td>
			<td><pre lang="json">
{
  "allowPrivilegeEscalation": false,
  "enabled": true,
  "runAsGroup": 1001,
  "runAsNonRoot": true,
  "runAsUser": 1001
}
</pre>
</td>
			<td>security context to use for the backend container</td>
		</tr>
		<tr>
			<td>backend.service.port</td>
			<td>int</td>
			<td><pre lang="json">
5000
</pre>
</td>
			<td>service port</td>
		</tr>
		<tr>
			<td>backend.volumeMounts</td>
			<td>list</td>
			<td><pre lang="json">
[]
</pre>
</td>
			<td>additional volume mounts for the backend container</td>
		</tr>
		<tr>
			<td>backend.volumes</td>
			<td>list</td>
			<td><pre lang="json">
[]
</pre>
</td>
			<td>additional Pod volumes used by the backend container</td>
		</tr>
	</tbody>
</table>
<h3>Database</h3>
<table>
	<thead>
		<th>Key</th>
		<th>Type</th>
		<th>Default</th>
		<th>Description</th>
	</thead>
	<tbody>
		<tr>
			<td>database.engine</td>
			<td>string</td>
			<td><pre lang="json">
"django.db.backends.postgresql"
</pre>
</td>
			<td>Django database engine</td>
		</tr>
		<tr>
			<td>database.host</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>database hostname; inferred from the bundled PostgreSQL database when empty</td>
		</tr>
		<tr>
			<td>database.name</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>database name; defaults to postgresql.auth.database when empty</td>
		</tr>
		<tr>
			<td>database.passwordSecret.key</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>key containing the database password; inferred from PostgreSQL values when empty</td>
		</tr>
		<tr>
			<td>database.passwordSecret.name</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>Secret containing the database password; inferred from PostgreSQL values when empty</td>
		</tr>
		<tr>
			<td>database.port</td>
			<td>int</td>
			<td><pre lang="json">
5432
</pre>
</td>
			<td>database port</td>
		</tr>
		<tr>
			<td>database.username</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>database username; defaults to postgresql.auth.username when empty</td>
		</tr>
	</tbody>
</table>
<h3>dbchecker</h3>
<table>
	<thead>
		<th>Key</th>
		<th>Type</th>
		<th>Default</th>
		<th>Description</th>
	</thead>
	<tbody>
		<tr>
			<td>dbchecker.enabled</td>
			<td>bool</td>
			<td><pre lang="json">
true
</pre>
</td>
			<td>enable the database readiness init container</td>
		</tr>
		<tr>
			<td>dbchecker.hostname</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>database hostname override; inferred from database settings when empty</td>
		</tr>
		<tr>
			<td>dbchecker.image.digest</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>Image digest for the dbchecker image; takes precedence over tag when set</td>
		</tr>
		<tr>
			<td>dbchecker.image.pullPolicy</td>
			<td>string</td>
			<td><pre lang="json">
"IfNotPresent"
</pre>
</td>
			<td>Image pull policy for the dbchecker image</td>
		</tr>
		<tr>
			<td>dbchecker.image.repository</td>
			<td>string</td>
			<td><pre lang="json">
"busybox"
</pre>
</td>
			<td>Docker image used to check Database readiness at startup</td>
		</tr>
		<tr>
			<td>dbchecker.image.tag</td>
			<td>string</td>
			<td><pre lang="json">
"1.38.0"
</pre>
</td>
			<td>Image tag for the dbchecker image</td>
		</tr>
		<tr>
			<td>dbchecker.port</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>database port override; inferred from database.port when empty</td>
		</tr>
		<tr>
			<td>dbchecker.resources</td>
			<td>object</td>
			<td><pre lang="json">
{
  "limits": {
    "cpu": "20m",
    "memory": "32Mi"
  },
  "requests": {
    "cpu": "20m",
    "memory": "32Mi"
  }
}
</pre>
</td>
			<td>Resource requests and limits for the dbchecker container</td>
		</tr>
		<tr>
			<td>dbchecker.securityContext</td>
			<td>object</td>
			<td><pre lang="json">
{
  "allowPrivilegeEscalation": false,
  "enabled": true,
  "runAsGroup": 1001,
  "runAsNonRoot": true,
  "runAsUser": 1001
}
</pre>
</td>
			<td>SecurityContext for the dbchecker container</td>
		</tr>
	</tbody>
</table>
<h3>Frontend</h3>
<table>
	<thead>
		<th>Key</th>
		<th>Type</th>
		<th>Default</th>
		<th>Description</th>
	</thead>
	<tbody>
		<tr>
			<td>frontend.env[0]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "API_BASE_URL",
  "value": "https://secobserve.dev/api"
}
</pre>
</td>
			<td>Base URL for API</td>
		</tr>
		<tr>
			<td>frontend.env[1]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_ENABLE",
  "value": "false"
}
</pre>
</td>
			<td>enable OIDC authentication</td>
		</tr>
		<tr>
			<td>frontend.env[2]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_AUTHORITY",
  "value": "https://oidc.secobserve.dev"
}
</pre>
</td>
			<td>oidc issuer</td>
		</tr>
		<tr>
			<td>frontend.env[3]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_CLIENT_ID",
  "value": "secobserve"
}
</pre>
</td>
			<td>OIDC client ID</td>
		</tr>
		<tr>
			<td>frontend.env[4]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_REDIRECT_URI",
  "value": "https://secobserve.dev/"
}
</pre>
</td>
			<td>OIDC client redirect URL</td>
		</tr>
		<tr>
			<td>frontend.env[5]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_POST_LOGOUT_REDIRECT_URI",
  "value": "https://secobserve.dev/"
}
</pre>
</td>
			<td>URI to redirect to after logout</td>
		</tr>
		<tr>
			<td>frontend.env[6]</td>
			<td>object</td>
			<td><pre lang="json">
{
  "name": "OIDC_PROMPT",
  "value": null
}
</pre>
</td>
			<td>OIDC prompt</td>
		</tr>
		<tr>
			<td>frontend.image.digest</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>image digest; takes precedence over tag when set</td>
		</tr>
		<tr>
			<td>frontend.image.pullPolicy</td>
			<td>string</td>
			<td><pre lang="json">
"IfNotPresent"
</pre>
</td>
			<td>image pull policy</td>
		</tr>
		<tr>
			<td>frontend.image.registry</td>
			<td>string</td>
			<td><pre lang="json">
"ghcr.io"
</pre>
</td>
			<td>image registry</td>
		</tr>
		<tr>
			<td>frontend.image.repository</td>
			<td>string</td>
			<td><pre lang="json">
"secobserve/secobserve-frontend"
</pre>
</td>
			<td>image repository</td>
		</tr>
		<tr>
			<td>frontend.image.tag</td>
			<td>string</td>
			<td><pre lang="json">
null
</pre>
</td>
			<td>image tag (uses appVersion value of Chart.yaml if not specified)</td>
		</tr>
		<tr>
			<td>frontend.replicaCount</td>
			<td>int</td>
			<td><pre lang="json">
1
</pre>
</td>
			<td>number of frontend replicas, only used when `architecture` is `ha`</td>
		</tr>
		<tr>
			<td>frontend.resources</td>
			<td>object</td>
			<td><pre lang="json">
{
  "limits": {
    "cpu": "500m",
    "memory": "1000Mi"
  },
  "requests": {
    "cpu": "500m",
    "memory": "1000Mi"
  }
}
</pre>
</td>
			<td>resource requirements and limits</td>
		</tr>
		<tr>
			<td>frontend.securityContext</td>
			<td>object</td>
			<td><pre lang="json">
{
  "allowPrivilegeEscalation": false,
  "enabled": true,
  "runAsGroup": 1001,
  "runAsNonRoot": true,
  "runAsUser": 1001
}
</pre>
</td>
			<td>securityContext to use for frontend container</td>
		</tr>
		<tr>
			<td>frontend.service.port</td>
			<td>int</td>
			<td><pre lang="json">
3000
</pre>
</td>
			<td>service port</td>
		</tr>
		<tr>
			<td>frontend.volumeMounts</td>
			<td>list</td>
			<td><pre lang="json">
[]
</pre>
</td>
			<td>additional volume mounts for the frontend container</td>
		</tr>
		<tr>
			<td>frontend.volumes</td>
			<td>list</td>
			<td><pre lang="json">
[]
</pre>
</td>
			<td>additional Pod volumes used by the frontend container</td>
		</tr>
	</tbody>
</table>
<h3>Huey</h3>
<table>
	<thead>
		<th>Key</th>
		<th>Type</th>
		<th>Default</th>
		<th>Description</th>
	</thead>
	<tbody>
		<tr>
			<td>huey.persistence.accessModes</td>
			<td>list</td>
			<td><pre lang="json">
[
  "ReadWriteOnce"
]
</pre>
</td>
			<td>access modes for the Huey PersistentVolumeClaim</td>
		</tr>
		<tr>
			<td>huey.persistence.annotations</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>annotations to add to the Huey PersistentVolumeClaim</td>
		</tr>
		<tr>
			<td>huey.persistence.enabled</td>
			<td>bool</td>
			<td><pre lang="json">
true
</pre>
</td>
			<td>persist the Huey queue across Pod restarts, only used when the database engine is SQLite</td>
		</tr>
		<tr>
			<td>huey.persistence.existingClaim</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>use an existing PersistentVolumeClaim instead of creating one</td>
		</tr>
		<tr>
			<td>huey.persistence.size</td>
			<td>string</td>
			<td><pre lang="json">
"1Gi"
</pre>
</td>
			<td>requested storage size for the Huey PersistentVolumeClaim</td>
		</tr>
		<tr>
			<td>huey.persistence.storageClass</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>storage class for the Huey PersistentVolumeClaim; use "-" to disable dynamic provisioning</td>
		</tr>
	</tbody>
</table>
<h3>Ingress</h3>
<table>
	<thead>
		<th>Key</th>
		<th>Type</th>
		<th>Default</th>
		<th>Description</th>
	</thead>
	<tbody>
		<tr>
			<td>ingress.annotations</td>
			<td>object</td>
			<td><pre lang="json">
{
  "nginx.ingress.kubernetes.io/proxy-read-timeout": "600",
  "nginx.ingress.kubernetes.io/proxy-send-timeout": "600",
  "nginx.ingress.kubernetes.io/ssl-redirect": "true"
}
</pre>
</td>
			<td>annotations to add to ingress</td>
		</tr>
		<tr>
			<td>ingress.enabled</td>
			<td>bool</td>
			<td><pre lang="json">
true
</pre>
</td>
			<td>If true, a Kubernetes Ingress resource will be created to the http port of the secobserve Service</td>
		</tr>
		<tr>
			<td>ingress.hostname</td>
			<td>string</td>
			<td><pre lang="json">
"secobserve.dev"
</pre>
</td>
			<td>hostname of ingress</td>
		</tr>
		<tr>
			<td>ingress.ingressClassName</td>
			<td>string</td>
			<td><pre lang="json">
"nginx"
</pre>
</td>
			<td>ingress class name</td>
		</tr>
		<tr>
			<td>ingress.paths</td>
			<td>list</td>
			<td><pre lang="json">
[]
</pre>
</td>
			<td>additional paths appended to the generated ingress rule</td>
		</tr>
	</tbody>
</table>
<h3>Postgresql</h3>
<table>
	<thead>
		<th>Key</th>
		<th>Type</th>
		<th>Default</th>
		<th>Description</th>
	</thead>
	<tbody>
		<tr>
			<td>postgresql.auth</td>
			<td>object</td>
			<td><pre lang="json">
{
  "database": "secobserve",
  "existingSecret": "",
  "password": "",
  "secretKeys": {
    "userPasswordKey": "password"
  },
  "username": "secobserve"
}
</pre>
</td>
			<td>authentication settings for the bundled PostgreSQL database</td>
		</tr>
		<tr>
			<td>postgresql.auth.database</td>
			<td>string</td>
			<td><pre lang="json">
"secobserve"
</pre>
</td>
			<td>Name of the database to create</td>
		</tr>
		<tr>
			<td>postgresql.auth.existingSecret</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>Name of an existing Secret with the database password</td>
		</tr>
		<tr>
			<td>postgresql.auth.password</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>Password of the database user; generated when empty and no existing Secret is configured</td>
		</tr>
		<tr>
			<td>postgresql.auth.secretKeys.userPasswordKey</td>
			<td>string</td>
			<td><pre lang="json">
"password"
</pre>
</td>
			<td>Key of the password in the existing Secret. Only used when `auth.existingSecret` is set.</td>
		</tr>
		<tr>
			<td>postgresql.auth.username</td>
			<td>string</td>
			<td><pre lang="json">
"secobserve"
</pre>
</td>
			<td>Name of the database user to create</td>
		</tr>
		<tr>
			<td>postgresql.enabled</td>
			<td>bool</td>
			<td><pre lang="json">
true
</pre>
</td>
			<td>Deploy a single-instance PostgreSQL database with the official `postgres` image. Intended for testing, use an operator like CloudNativePG or a managed database for production.</td>
		</tr>
		<tr>
			<td>postgresql.extraArgs</td>
			<td>list</td>
			<td><pre lang="json">
[]
</pre>
</td>
			<td>Additional arguments for the `postgres` server, e.g. `["-c", "max_connections=200"]`</td>
		</tr>
		<tr>
			<td>postgresql.fullnameOverride</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>Override the name of the PostgreSQL Service, StatefulSet and Secret; defaults to `<release>-postgresql`</td>
		</tr>
		<tr>
			<td>postgresql.image</td>
			<td>object</td>
			<td><pre lang="json">
{
  "digest": "",
  "pullPolicy": "IfNotPresent",
  "registry": "docker.io",
  "repository": "postgres",
  "tag": "18-alpine"
}
</pre>
</td>
			<td>PostgreSQL image; the major version must stay the same across upgrades of an existing database</td>
		</tr>
		<tr>
			<td>postgresql.persistence.size</td>
			<td>string</td>
			<td><pre lang="json">
"8Gi"
</pre>
</td>
			<td>Size of the PersistentVolumeClaim for the database</td>
		</tr>
		<tr>
			<td>postgresql.persistence.storageClass</td>
			<td>string</td>
			<td><pre lang="json">
""
</pre>
</td>
			<td>Storage class of the PersistentVolumeClaim; `-` disables dynamic provisioning, empty uses the default class</td>
		</tr>
		<tr>
			<td>postgresql.resources</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>Resource requests and limits for the PostgreSQL container</td>
		</tr>
	</tbody>
</table>
<h3>Service</h3>
<table>
	<thead>
		<th>Key</th>
		<th>Type</th>
		<th>Default</th>
		<th>Description</th>
	</thead>
	<tbody>
		<tr>
			<td>service</td>
			<td>object</td>
			<td><pre lang="json">
{
  "annotations": {},
  "type": "ClusterIP"
}
</pre>
</td>
			<td>defines the secobserve http service</td>
		</tr>
		<tr>
			<td>service.annotations</td>
			<td>object</td>
			<td><pre lang="json">
{}
</pre>
</td>
			<td>annotations to add to the Service</td>
		</tr>
		<tr>
			<td>service.type</td>
			<td>string</td>
			<td><pre lang="json">
"ClusterIP"
</pre>
</td>
			<td>Service type of service</td>
		</tr>
	</tbody>
</table>

----------------------------------------------
Autogenerated from chart metadata using [helm-docs v1.14.2](https://github.com/norwoodj/helm-docs/releases/v1.14.2)
