# Test files of the Snyk parser

The files were not produced by a scan for SecObserve. They are assembled from examples that Snyk has published in its GitHub repositories under the [Apache License 2.0](http://www.apache.org/licenses/LICENSE-2.0), Copyright Snyk Ltd.

| File | Source |
|------|--------|
| `open_source_single_project.json` | Vulnerabilities: [snyk/cli-extension-os-flows](https://github.com/snyk/cli-extension-os-flows/tree/644c62b8dbf50da86747ee512fea828daedca2e9/internal/legacy/transform/__snapshots__) `TestFindingToLegacyVulns_1.snap`, `Test_conversion_snapshot_1.snap` |
| `open_source_multiple_projects.json` | Vulnerabilities: [snyk/cli-extension-os-flows](https://github.com/snyk/cli-extension-os-flows/tree/644c62b8dbf50da86747ee512fea828daedca2e9/internal/legacy/transform) `__snapshots__/TestFindingToLegacyVulns_Maven_1.snap`, `testdata/policySeverityChange-legacy.json` and [snyk/snyk-to-html](https://github.com/snyk/snyk-to-html/blob/c3e395eaad41bb812529b4f8352e76914a838152/test/fixtures/multi-test-report.json) `test/fixtures/multi-test-report.json` |
| `container.json` | [snyk/cli](https://github.com/snyk/cli/blob/ba25ec1d7c607dee0d190fcb3851a3e01663aad5/test/fixtures/container-app-vulns/resultJsonDataNonGrouped.json) `test/fixtures/container-app-vulns/resultJsonDataNonGrouped.json` |

Changes to the originals:

* A selection of the vulnerabilities, descriptions are reduced to the overview and references to the first two.
* Removed are credits, local paths, vulnerable functions, patches, hashes, applied policies and the remediation summary.
* Names of organizations and of internal packages are replaced, the image in `container.json` has got a tag.
* The project attributes around the vulnerabilities in the `open_source_*` files are written by hand, following [`LegacyVulnerabilityResponse`](https://github.com/snyk/cli-extension-os-flows/blob/644c62b8dbf50da86747ee512fea828daedca2e9/internal/legacy/definitions/legacy-json.tsp).
