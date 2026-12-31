# Supported scanners

## Types

There are different types of vulnerability scans:

* **SCA / Software Composition Analysis**: Modern systems are not completely rewritten from scratch, but many basic functions are used as libraries. This applies not only to application code, but in the case of Docker, also to operating system functions and programmes. All these components can have known vulnerabilities that can be exploited by attackers.
* **SAST application / Static Application Security Testing**: Many problems can be detected in the code through rule-based searches, e.g. injections or weak encryption. Tools exist for all common programming languages.
* **SAST infrastructure**: Also for Infrastructure as Code (Dockerfile, Helm Charts, Terraform, ...) many problems can be found with rule-based searches before applying the code to set up the infrastructure.
* **Secrets**: Secrets such as passwords or API keys must not be checked into repositories with the code, and there are tools that search, for example, Git repositories across the entire version history for such secrets.
* **DAST / Dynamic Application Security Testing:**: This class is black-box security testing where the tests are performed by attacking an application (typically web applications or APIs) from the outside. The tests can be passive, where only anomalies are looked for, or active attacks on the system. 
* **Cloud infrastructure:** The running infrastructure, e.g. a Kubernetes cluster, can also be checked for vulnerabilities both with internal views (tests that run inside the infrastructure) and external views (tests from outside via the internet).
* **IAST / Interactive Application Security Testing**: IAST works inside an application by instrumenting the code to detect and report issues while the application is running.

## Data formats

While every vulnerability scanner writes its own format, there are 2 standardized formats that are implemented by several scanners:

* **[CycloneDX](https://cyclonedx.org)**: CycloneDX is a Software Bill of Material (SBOM), that contains information about components of a system and their vulnerabilities. It is typically used by SCA scanners. A CycloneDX file can either be imported to get vulnerabilities ([Import vulnerabilities](../usage/import_observations.md)) or to get components with their licenses ([Upload SBOMs](../usage/upload_sbom.md)).

* **[SARIF](https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=sarif)**: The Static Analysis Results Interchange Format is an OASIS standard which is implemented by a lot of SAST scanners.

This means the `CycloneDX` and `SARIF` parsers can import data from a variety of vulnerability scanners, while other vulnerability scanners need a dedicated parser for their special data format.

Convert findings from scanners without a dedicated parser to the [SecObserve format](secobserve_format.md) and import them as a file.

## Scanners

These scanners have been tested with SecObserve:

| Scanner | Parser | Source |
|--------|---------|--------|
| **SCA** |
| [Dependency Track](https://dependencytrack.org) | Dependency Track | [API](../integrations/api_import.md#dependency-track) |
| [Dependency Check](https://jeremylong.github.io/DependencyCheck) | SARIF ^1)^ | File |
| [Grype](https://github.com/anchore/grype) | CycloneDX | File |
| [Snyk Open Source and Snyk Container](https://docs.snyk.io/developer-tools/snyk-cli) ^2)^ | Snyk | File |
| [Trivy](https://aquasecurity.github.io/trivy) | CycloneDX | File |
| **SAST application** |
| [Bandit](https://bandit.readthedocs.io/en/latest) | SARIF | File |
| [ESLint](https://github.com/nodesecurity/eslint-plugin-security) | SARIF | File |
| [Find-Sec-Bugs](https://find-sec-bugs.github.io) | SARIF | File |
| [Semgrep](https://semgrep.dev/docs) | SARIF | File |
| **SAST infrastructure** |
| [Checkov](https://www.checkov.io/1.Welcome/Quick%20Start.html) | SARIF | File |
| [KICS](https://docs.kics.io/latest) | SARIF | File |
| [tfsec](https://aquasecurity.github.io/tfsec) | SARIF | File |
| [Trivy](https://aquasecurity.github.io/trivy) | SARIF | File |
| **Secrets** |
| [Betterleaks](https://betterleaks.com) ^3)^ | Betterleaks | File |
| [Gitleaks](https://gitleaks.io) | Gitleaks | File |
| [Trivy](https://aquasecurity.github.io/trivy) | SARIF | File |
| **DAST** |
| [CryptoLyzer](https://gitlab.com/coroner/cryptolyzer) ^4)^ | CryptoLyzer | File |
| [DrHeader](https://github.com/Santandersecurityresearch/DrHeader) | DrHeader | File |
| [Nuclei](https://github.com/projectdiscovery/nuclei) ^5)^ | Nuclei | File |
| [ZAP](https://www.zaproxy.org) | ZAP | File |
| **Cloud infrastructure** |
| [Azure Defender for Cloud](https://learn.microsoft.com/en-us/azure/defender-for-cloud/) ^6)^ | Azure Defender | File |
| [Prowler 3](https://github.com/prowler-cloud/prowler)| Prowler 3 | File |
| [Prowler 4](https://github.com/prowler-cloud/prowler)| OCSF (Open Cybersecurity Schema Framework) | File |
| [Trivy Operator Prometheus](https://github.com/aquasecurity/trivy-operator) | JSON | [API](../integrations/api_import.md#trivy-operator-prometheus) |

^1)^ This is the exception to the rule. Even though SARIF is more suited for static code analysis, it works for Dependency Check.

^2)^ Export the results of `snyk test` or `snyk container test` with `--json-file-output=<file>.json`; `--group-issues` is not supported. All dependency paths of a vulnerability in a package are merged into one observation. The severity is taken from Snyk and not calculated from CVSS, because it considers the rating of the Linux distribution and the policies of the organization. License issues are not imported, because SecObserve has its own [license management](../usage/license_management.md). Vulnerabilities ignored in Snyk are only imported if Snyk has been run with `--ignore-policy`. A file with an error for one of its projects is rejected, otherwise the observations of this project would be set to `Resolved`. Use `--fail-fast` together with `--all-projects`, otherwise Snyk leaves out projects it could not test and their observations are set to `Resolved`. For `snyk code test` and `snyk iac test` export the results with `--sarif-file-output=<file>.sarif`, they are imported by the SARIF parser.

^3)^ Export the results as JSON; JSON Lines (`.jsonl`) is not supported. Since v2.0 this is done with `--output <file>.json` (`-o`), e.g. `betterleaks git . --redact -o betterleaks.json`, before v2.0 with `--report-format json --report-path <file>.json`. Reports of incomplete scans (`"state": "incomplete"`, since v2.0) are rejected, because observations missing in the report would be set to `Resolved`.

^4)^ The CryptoLyzer parser checks the results (TLS versions, cipher suites, elliptic curves, Diffie-Hellman key size and signature algorithms) against BSI (Bundesamt für Sicherheit in der Informationssicherheit) and [TLSRef](https://tlsref.org/) recommendations. Cipher suites with CBC mode are reported if the server does not support the encrypt-then-MAC extension. Elliptic curves smaller than 384 bits, which are recommended by BSI or TLSRef but deprecated by [NIST](https://csrc.nist.gov/projects/crypto-transitions/timelines), are reported in a separate observation `Elliptic curves deprecated by NIST` with severity `Low`. Server certificates with such a key are reported as `Certificate keys deprecated by NIST`, also with severity `Low`. If the NIST timelines are not relevant for you, a [rule](../usage/rule_engine.md) can set the status of these observations.

^5)^ Export the results with `-json-export` (`-je`), which writes a JSON array; JSON Lines (`-jsonl`) is not supported. Nuclei's SARIF marks every result as `kind: open`, and the SARIF parser skips such results. Up to 10 results per observation are stored as evidence; `-omit-raw` (`-or`) removes the raw request and response, but `curl-command` still holds the request headers and body. Since v3.11.0 Nuclei masks the `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie` and `X-Api-Key` headers; other secret headers or parameters need `-redact <name>`, which reaches the JSON export only since v3.8.0. Credentials in the target URL (`https://user:password@...`) are also stored in the evidence. Templates that put random values into the URL path create a new observation on every scan.

^6)^ The results of Azure Defender for Cloud have to be exported manually in CSV format from the Azure Portal.

[GitHub actions and GitLab CI templates](../integrations/github_actions_and_templates.md) support running vulnerability checks and importing the results into SecObserve via GitHub workflows or GitLab CI pipelines in an efficient way.
