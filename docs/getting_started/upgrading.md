# Upgrading

## Generic upgrade procedure

* Frontend and backend shall always be started with the same version number. 

* The Docker Compose files `docker-compose-prod-mysql.yml` and `docker-compose-prod-postgres.yml` in the folder `docker-compose` of the GitHub repository always use the most recent released version of SecObserve.

* The database structure will automatically be updated to the reflect the latest changes, when the backend container gets started. **Always make a backup of your database before upgrading, in case something should go wrong.**

* There will be specific upgrade instructions if necessary, e.g. when there are new configuration parameters.

## Release 1.73.0

**Notable changes**

* The OSV scan finds vulnerabilities of Debian, Ubuntu, Alpine and Docker Hardened Images packages by the name of their source package, e.g. `openssl` for `libssl3`. The next OSV scan can create many new observations for products with these packages: one per vulnerability and installed package of an affected source package, including vulnerabilities that the distribution has not fixed. This needs the qualifier `upstream` in the PURLs, which is set for example by Syft. For Trivy, SecObserve adds the qualifier during the SBOM import, so SBOMs from Trivy have to be uploaded again. See [Vulnerability scanning from OSV](../integrations/osv_scan.md).
* The OSV scan compares the versions of Debian, Ubuntu, Alpine, Wolfi and Chainguard packages by the rules of their package manager. The next OSV scan can change the observations of these packages:
    * Alpine, Wolfi and Chainguard: vulnerabilities that were missed before are found, and observations are resolved if the installed version is already fixed, e.g. `1.37.0-r10` was treated as older than `1.37.0-r9`.
    * Debian and Ubuntu: more observations have a recommendation, and observations with low confidence are resolved if the installed version is already fixed.
* The CryptoLyzer parser checks against the current recommendations of BSI and TLSRef, and reports elliptic curves and certificate keys deprecated by NIST. The next import can create new observations, most often for the signature algorithms `RSA_SHA256`, `RSA_SHA384` and `RSA_SHA512`, which BSI recommended only until 2025. See [Supported scanners](../integrations/supported_scanners.md).

## Release 1.70.0

**Notable changes**

* [CycloneDX CBOMs](https://cyclonedx.org/capabilities/cbom/) can be imported with the SBOM import to store and show an inventory of cryptographic assets.

## Release 1.69.0

**Notable changes**

* Since 2026-12-08, cvss-bt no longer commits cvss-bt.csv to its repository and publishes it only as an asset of its daily releases. The old URL returns 404, so the periodic task Import EPSS and cvss-bt fails on every instance. This has been fixed with this release.

## Release 1.68.0

**Notable changes**

* The conversion of product descriptions from HTML to Markdown, introduced with release 1.34.0, has been removed. Installations with a release older than 1.34.0 must first upgrade to a release between 1.34.0 and 1.67.0, otherwise their product descriptions stay in HTML.
* The Helm chart replaces Bitnami's legacy PostgreSQL chart with the official `postgres` image. An existing bundled database has to be migrated with a dump and restore, see [Upgrading from chart version 1.x](installation.md#database).

## Release 1.67.0

**Security notice**

This release fixes a security advisory: [API token authentication checks every stored token hash, allowing an unthrottled denial of service](https://github.com/SecObserve/SecObserve/security/advisories/GHSA-7h6w-rfmm-r4xr)

**Notable changes**

* The [exploit information](../integrations/exploit_information.md) from cvss-bt now only sets a CVSS vector for observations without any CVSS vector. Before, a CVSS 3 vector from cvss-bt was set for observations that had only a CVSS 4 vector from the scanner, and vice versa. Observations that already got such an additional vector lose it with their next import, while observations that are not imported again keep it.

## Release 1.65.0

**Security notice**

This release fixes two security advisories:
- [Raw HTML in markdown fields can redirect users to an external site](https://github.com/SecObserve/SecObserve/security/advisories/GHSA-945g-2xcx-qx56)
- [Stored HTML injection / XSS in the markdown editor through raw HTML](https://github.com/SecObserve/SecObserve/security/advisories/GHSA-2rg9-vgcc-hp58)

## Release 1.64.0

**Security notice**

This release fixes a security advisory: [SSRF protection of webhook notifications can be bypassed with a backslash URL or DNS rebinding](https://github.com/SecObserve/SecObserve/security/advisories/GHSA-w76r-72pp-52j7)

**Notable changes**

There is a new [full text search](../usage/full_text_search.md) for observations, which searches in their texts, origins and the comments of their observation log. It is only available with PostgreSQL and deactivated by default, because it needs additional indexes in the database. Administrators activate it with the management command `python manage.py full_text_search activate` in the backend container, see [Activation](../usage/full_text_search.md#activation).

## Release 1.63.0

**Security notice**

This release fixes three security advisories:

* [OIDC authentication does not validate the token issuer (iss)](https://github.com/SecObserve/SecObserve/security/advisories/GHSA-h2w8-cwrc-rxmm)
* [Server-Side Request Forgery (SSRF) via Api_Configuration.base_url, with an internal port-scan oracle](https://github.com/SecObserve/SecObserve/security/advisories/GHSA-2hrr-r4rg-pc6r)
* [Server-Side Request Forgery (SSRF) via Product.issue_tracker_base_url](https://github.com/SecObserve/SecObserve/security/advisories/GHSA-f9vv-6hwf-2m78)

**Breaking changes**

* The backend validates the issuer (`iss` claim) of OpenID Connect tokens. By default, it must match the `issuer` published in the OpenID configuration at `OIDC_AUTHORITY/.well-known/openid-configuration`, otherwise the token is rejected with the message `Invalid issuer`. The new backend environment variable `OIDC_ISSUER` has to be set in these cases, see [Issuer validation](../integrations/oidc_authentication.md#issuer-validation):
    * The backend reaches the OpenID Connect provider with another URL than the browser, e.g. an internal service name in Docker or Kubernetes.
    * The provider publishes a templated issuer, like the multi-tenant endpoints of Microsoft Entra ID with `{tenantid}`.
* Requests to the base URLs of [API imports](../integrations/api_import.md) (Dependency-Track, Trivy Operator Prometheus) and [issue trackers](../integrations/issue_trackers.md) (GitHub, GitLab, Jira) don't follow HTTP redirects anymore. A base URL that only worked because of a redirect, e.g. from `http` to `https` or to a moved host, has to be changed to the final URL. Otherwise the connection test, the import or the issue tracker synchronization fails.
* Connection errors for API imports and issue trackers don't show the error text of the request anymore, only the HTTP status code if there is one. The full error can be found in the log of the backend.

## Release 1.62.0

**Notable changes**

* Administrators should set the environment variable `TIME_ZONE` (current default is `CET`), see [Configuration](configuration.md#backend) for more information how to set this values. It controls:
    * The day of the metrics, i.e. when a new day of the metrics starts
    * The expiry dates of risk acceptances and API tokens
    * The start of the day at midnight for the age filters of observations, products and licenses, e.g. `Today` or `Past 7 days`
    * The times in the exports to Excel and CSV, which were in UTC before. Excel files contain the local time without a time zone, CSV files contain the time with its offset, e.g. `2026-09-28 12:30:00+02:00`,
    * The hours of the background tasks in the `Settings`. They stay in UTC if `TIME_ZONE` is not set, so the schedules of existing installations don't move, see [Time zone of the background tasks](configuration.md#time-zone-of-the-background-tasks).

## Release 1.61.0

**Security notice**

* This release fixes [GHSA-xw8h-vrwc-9f5r](https://github.com/SecObserve/SecObserve/security/advisories/GHSA-xw8h-vrwc-9f5r).

**Breaking changes**

* The exports of observations to Excel and CSV have more human readable column names and some of the filenames have been changed.

## Release 1.59.0

**Notable changes**

* Components are now first class citizens and are created automatically, either when observations are imported or when an SBOM is uploaded. The migration after the update initialises the components and may work longer than usual for installations with a lot of observations or license components. This might break startup healthchecks on Kubernetes installations, which then need to be adapted.
* On Kubernetes installations with the architecture `ha` the migration runs as a Helm `pre-upgrade` hook, so the pods of the old release keep writing observations while it is running. It is recommended to pause pipelines that upload data until the upgrade has finished, otherwise the migration and the imports compete for database locks.
* Notifications for several events can be sent to users email addresses with a personal opt-in model, see <https://secobserve.github.io/SecObserve/usage/notifications/> for more details.


## Release 1.58.0

**Notable changes**

* There is an architectural change. Background tasks are not queued in a SQLite database anymore, but in the same database as the other SecObserve data.


## Release 1.49.0

**Security notice**

* The HMAC key to encrypt the JWT to authorize SecObserve users (not OIDC) might not have been initialized properly, which can lead to less secure tokens. With this release it will be initialized with the first use of a token after the update, i.e. the first interaction of a user. All tokens will be unusable and users will have to login again.

**Notable and breaking changes**

* There is a new status `Affected` for observations and a new concept called *active* observertions. These are observations with the status `Open`, `Affected` and `In review`, because observations in these status need attention. This changed the name of some attributes in the API from `open_STATUS_observation_count` to `active_STATUS_observation_count`.  
* Additionally there is a new attribute `priority` for observations.That is a value between 1 and 99 which can be set by Rego rules and assessments.
* General rules and Product rules can now be defined in 2 ways. With a fixed set of fields as before or using the [OPA policy language Rego](https://www.openpolicyagent.org/docs/policy-language), see [Rego rules](../usage/rule_engine.md#rego-rules).


## Release 1.47.0

**Breaking changes**

* The OIDC attribute `prompt` is now configurable and it is not set as default. To return to the former behaviour, you have to set the environment variable `OIDC_PROMPT=select_account` for the frontend in your installation. For further details search for `prompt` in the [OpenID specification](https://openid.net/specs/openid-connect-core-1_0.html).


## Release 1.46.0

**Breaking changes**

* The results of API list endpoints for `products/`, `license_components/`, `licences/`, `license_groups/` and `license_policies/` contained some attributes that were used to streamline the user interface for single instances but are not necessary for list views and needed a lot of interactions with the database. These attributes have been removed from the result sets for performance optimization.


## Release 1.42.0

!!! warning
    The database migration in version 1.42.0 did not work on some installations with MySQL databases and aborted with an error message. MySQL users should skip this version and update directly to 1.43.0.


**Breaking changes**

!!! info
    The location of the Docker images has been changed with release 1.42.0, they are now stored in a GitHub container registry:

    * **ghcr.io/secobserve/secobserve-backend**
    * **ghcr.io/secobserve/secobserve-frontend**

    Please adjust your pull statements accordingly.


## Release 1.40.0

**Breaking changes**

* The field `[origin_]component_purl_namespace` has been removed from the APIs for `observations`, `license_components` and `components`. Users of the API shall parse the `[origin_]component_purl` if they need any of its attributes.

## Release 1.38.0

**Notable change**

* Microsoft is rotating the root certificate for the flexible Azure Database for MySQL see [https://learn.microsoft.com/en-us/azure/mysql/flexible-server/concepts-root-certificate-rotation](https://learn.microsoft.com/en-us/azure/mysql/flexible-server/concepts-root-certificate-rotation). This release contains the new certificates.

## Release 1.37.0

**Breaking changes**

* The API for `license_components` has been changed, due to the rename of the existing license fields to `imported_declared_license_...` in [https://github.com/SecObserve/SecObserve/pull/3229](https://github.com/SecObserve/SecObserve/pull/3229).

## Release 1.30.0

**Notable change**

* If multiple licenses have been found for a component, they are now evaluated like an `AND` expression. If for example one license is `Allowed` and the other one is `Forbidden`, the component is evaluated as `Forbidden`. An explicit rule in a License Policy is not necessary anymore. This new behaviour comes into effect with the next import of components.
* There is now an explicit menu in the UI and an API endpoint to import SBOMs to get all components with their licenses and dependencies, see [Upload SBOMs](../usage/upload_sbom.md).

## Release 1.26.0

**Breaking changes**

* The attribute `unknown_license` in License Components and License Policies has been renamed to `non_spdx_license`. This was necessary to avoid confusion with the License Policy evaluation result `Unknown`, when a license is not included in the License Policy.
* Additionally the attributes `name`, `version`, `name_version`, `dependencies`, `purl`, `purl_type` and `cpe` in License Components have been renamed to `component_name`, `component_version`, `component_name_version`, `component_dependencies`, `component_purl`, `component_purl_type` and `component_cpe` respectively. This brings it more in line with the component information in Observations.

**Notable change**

* The parser does not need to specified anymore when importing observations from files via the API or the UI. The parser is detected automatically by the content of the imported file. If the parser is still in the attributes of the API call, it will be ignored.

## Release 1.22.0

**Breaking changes**

* Due to a library change, the `OCSF (Open Cybersecurity Schema Framework)` parser now only supports reports from Prowler 4.5.0 and above.


## Release 1.21.0

**Breaking changes**

* There was a typo in severities, where there was a missing "n" in "Unknown". This has been fixed in the code as well as in the data. If you use the severity "Unknown" in API calls, you need to change it from "Unkown" to "Unknown".


## Release 1.18.0

**Breaking changes**

* The `Prowler` parser has been renamed to `Prowler 3`, because it supports only Prowler up to version 3. For Prowler version 4 and above use the `OCSF (Open Cybersecurity Schema Framework)` parser.
* Component dependencies are now shown as a diagram. To do this, the format of the dependencies in the database had to be changed. The migration to the new format is not completely lossless and might loose some information. With the next import of observations, the dependencies will be complete again.

## Release 1.5.0

**Breaking changes**

* The tag of the docker image is not part of the identity hash anymore, to allow updates of the docker image within a vulnerability check without creating a new observation.

## Release 1.3.0

**Breaking changes**

* The [ZAP project](https://www.zaproxy.org) has had a rebranding as a result of the move to the Software Security Project. To reflect this, the name of the parser has been changed from `OWASP ZAP` to `ZAP`. The GitLab template and GitLab action for `ZAP` have been renamed as well. These changes are not backwards compatible, so you need to update your configuration files and pipelines.

## Release 1.1.0

**Breaking changes**

* When OIDC authentication is used, the environment variable `OIDC_CLIENT_ID` needs to be set for the backend as well. See [Configuration](configuration.md) and [OpenID Connect authentication](../integrations/oidc_authentication.md) for details.

## Release 1.0.0

**Breaking changes**

* SecObserve now supports different OpenID Connect providers for authentication and the Microsoft specific dependencies have been removed. Thus the `AAD_` configuration parameters are not valid anymore and have been replaced with `OIDC_` parameters, see [Configuration](configuration.md) and [OpenID Connect authentication](../integrations/oidc_authentication.md) for details.

## Release 0.9.9

**Breaking changes**

* The value of the configuration parameter `MYSQL_AZURE` has been changed from `true` to `flexible` or `single`, depending on the type of Azure Database for MySQL. See [Configuration](configuration.md) for details.

## Release 0.9.1

**Breaking changes**

* The SSLyze parser has been replaced by the CryptoLyzer parser due to licensing reasons. Even though the SSLyze parser may still be seen in the list of parsers, you cannot use it for imports anymore. The CryptoLyter parser generates the same kind of results, adding information about signature algorithms.

* The project name `secobserve_prod` has been set in `docker-compose-prod-mysql.yml` and `docker-compose-prod-postgres.yml`. This was necessary to assign defined network names, but it changes the name of the database volume. You need to dump the database content to a file before the upgrade and restore it after the upgrade.
