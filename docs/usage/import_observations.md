# Import observations

## Import from CI pipelines via the API

[GitHub actions and GitLab CI templates](../integrations/github_actions_and_templates.md) support running vulnerability checks and importing the results into SecObserve via GitHub workflows or GitLab CI pipelines in an efficient way.

## Import from the frontend

Alternatively observations can be imported via the user interface. When showing a product, there are buttons to either upload a file or to import from an API:

![Start import](../assets/images/screenshot_import_1.png)

#### Upload of files

![Upload of files](../assets/images/screenshot_import_2.png){ width="50%" style="display: block; margin: 0 auto" }

A file needs to be selected. The parser to interpret the content of the file will be detected automatically. Optional are attributes for the branch / version, service, docker image, endpoint URL and Kubernetes cluster.

When the archive is switched on, the unchanged file of every successful upload is kept, see [Uploaded files](uploaded_files.md).

Some scanners write an empty JSON list (`[]`) when they find nothing, e.g. Betterleaks or DrHeader. An empty list does not contain the name of the scanner, therefore the parser is taken from the previous observations for the same product, branch / version, service and file name, and these observations are set to `Resolved`. The file name has to be the same as in the previous import. If there are no previous observations, the upload is successful and a vulnerability check without a scanner name is created.

When uploading a CycloneDX file here, only the vulnerabilities will be imported. To import all components with their licenses, [Upload SBOM](../usage/upload_sbom.md) has to be used.

#### API import

![API import](../assets/images/screenshot_import_3.png){ width="50%" style="display: block; margin: 0 auto" }

Before importing observations from an API, an [API configuration](../integrations/api_import.md#api-configuration) needs to be created for the product. This API configuration specifies how to access the API (URL, API key,Query, Basic Authentication, SSL Verify, ...). Optional for the import are attributes for the branch / version, service, docker image, endpoint URL and Kubernetes cluster.

## Import algorithm

The import algorithm has to decide, if an observation already exists and needs to be updated or it is new and needs to be created. But how does the import algorithm identifies an observation to make this decision? Two terms help to understand how that works:

* **Identity hash**: The `identity hash` is a SHA256 hash code of the concatenation of the observation's title and all its origins ^[1]^. Two observations with the same `identity hash` are defined as identical.
* **Vulnerability check**: An import for one product, one branch / version, one service and one file name resp. one API configuration is a so-called vulnerability check. The OSV and VulnerableCode scans have neither of them, there each scanner has its own vulnerability check. Manually created observations don't belong to a vulnerability check, so no import changes them.

A flowchart visualizes the import algorithm:

```mermaid
    flowchart TD
    read(Read observations for a vulnerability check) --> all_observations{For all observations of this vulnerability check}
    all_observations -- with observation --> identity{Identical observation in the same vulnerability check?}
    subgraph Create or update
    identity -- yes --> update(Update existing observation)
    identity -- no --> create(Create new observation)
    end
    all_observations -- finished ----> resolved(Set status to **Resolved** for all untouched observations of this vulnerability check)

```

*[1]: The tag of the docker image is not part of the `identity hash` to allow updates of the docker image without creating a new observation.*

## Cross-scanner deduplication

Sometimes it makes sense to run different scanners on the same target, e.g. Trivy and Grype for the same Docker container, to make sure not to miss a vulnerability. When the parameter **Enable cross scanner deduplication** in the [Settings](../getting_started/configuration.md#administration-in-secobserve) is activated, then the second imported observation with for the same product / branch / service / origin and a different scanner will not be stored, but a log entry is written.

Observations that the other scanner doesn't find anymore, or that have been assessed as `Resolved` or `Duplicate`, are not taken into account, so that a vulnerability found by only one of the scanners is still reported. An observation that has been resolved and is found again stays resolved as long as another scanner finds it as well.

If the same vulnerability of a component is found with and without a Docker image, e.g. by a scan of the image and by the OSV scan, only the observation with the Docker image is kept, even if both have the same scanner. The one without a Docker image is not stored, or set to `Resolved` with its next import. After the observation with the Docker image has been resolved, it is opened again with its next import. Both need the same product / branch / service, the same component with the same PURL, without regard to its qualifiers, and the same origins apart from the Docker image.

## Initial status of observations

The initial status of imported observations is `Open` by default. If the attribute **Status "In review" for new observations** in a Product or a Product Group is set to `true`, the initial status of new observations will be `In review` for the respective Product or all Products of the Product Group.
