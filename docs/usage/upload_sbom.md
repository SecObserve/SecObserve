# Upload SBOMs

Uploading an SBOM for a Product or Branch / Version imports all [components](../usage/components.md) with their licenses and dependencies. This is a precondition to use [License management](../usage/license_management.md) or [OSV scanning](../integrations/osv_scan.md). When uploading a CycloneDX file, no vulnerabilities will be imported, just components with their licenses. To import vulnerabilities from a CycloneDX file, [Import observations](../usage/import_observations.md) has to be used.

Currently [CycloneDX](https://cyclonedx.org/) and [SPDX](https://spdx.dev) files are supported, both in JSON format.


## Import from CI pipelines via the API

There is a [GitHub action and GitLab CI template](../integrations/github_actions_and_templates.md) available to import an SBOM shortly.

Alternatively, the [REST API](../integrations/rest_api.md) can be used to import an SBOM, with the endpoints `/api/import/file_upload_sbom_by_id/` and `/api/import/file_upload_sbom_by_name/`.


## Import from the frontend

Additionally observations can be imported via the user interface. When showing a product, there is a respective button in the **Import** menu:

![Start import](../assets/images/screenshot_import_sbom_1.png)

![Upload of files](../assets/images/screenshot_import_sbom_2.png){ width="50%" style="display: block; margin: 0 auto" }

A file needs to be selected. The parser to interpret the content of the file will be detected automatically. The Branch / Version is optional.

When uploading a CycloneDX file here, no vulnerabilities will be imported, just components with their licenses. To import vulnerabilities from a CycloneDX file, [Import observations](../usage/import_observations.md) has to be used.

## Dependency tree

When the tab **Licenses / Components** of the Product view is open, there is a button **Dependency tree** next to **Export**. It opens a page with the dependency tree of the SBOM that was imported last. If a Branch / Version is set in the filter of the list, it is the last SBOM of that Branch / Version. If the product has several uploaded SBOMs, another one can be selected on the page. Every SBOM has its own URL, which can be bookmarked or shared.

All components of the selected SBOM are shown as a tree from left to right, where the dependencies of a component can be expanded and collapsed with the button at the right end of its box.

* A component is shown below every component that depends on it. The number on the button is the number of its direct dependencies.
* The components are sorted alphabetically. Components that are not related to another component in the SBOM are shown at the end of the first level.
* Components that depend on themselves via other components are marked as `circular` and cannot be expanded further.
* The ecosystem of a component, e.g. `pypi` or `npm`, is shown after its name, if it is known.
* The name of a component is a link to its details, going back in the browser returns to the tree as it was before.

Large trees can be moved by dragging them with the mouse and zoomed with the buttons **+** and **-**, the button between them returns to the standard zoom. The tree can be used with the keyboard as well:

| Key                | Action                                                                                                   |
|--------------------|----------------------------------------------------------------------------------------------------------|
| **Down** / **Up**  | Go to the next / previous component on the same level, after the last / first one to that of the parent  |
| **Right**          | Show the dependencies, or go to the first dependency if they are already shown                           |
| **Left**           | Hide the dependencies, or go to the parent if they are already hidden                                    |
| **Enter**          | Open the details of the component                                                                        |

The dependencies of components with a very large number of dependency paths were not stored completely before release 1.72.0. These SBOMs have to be uploaded again to get a complete tree. If several hundred components depend directly on the same component, some of these dependencies might still be missing. The page shows a warning if it detects missing dependencies, but for SBOMs uploaded before release 1.72.0 they can't always be detected.

## Import algorithm

The import algorithm to decide, if a component with its license already exists it is new is similar as for [importing observations](../usage/import_observations.md#import-algorithm).
