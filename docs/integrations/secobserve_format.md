# SecObserve format

Use the SecObserve JSON format to import findings from scanners that do not have a dedicated parser.
The root object must set `format` to `SecObserve`.
Set `observations` to a list of observation objects.
Save the file with the extension `.json`.

```json
{
    "format": "SecObserve",
    "observations": [
        {
            "title": "Reflected input in search results",
            "origin_endpoint_url": "https://example.com/search?q=example",
            "parser_severity": "High",
            "cwe": 79,
            "vulnerability_id": "EXAMPLE-2026-0001",
            "description": "The search result page renders the q parameter without escaping it.",
            "recommendation": "Escape the q parameter before rendering it.",
            "references": ["https://example.com/advisory"],
            "scanner": "example-scanner / 1.0",
            "request": "GET /search?q=example HTTP/1.1"
        }
    ]
}
```

## Keys

Each observation supports the following keys.

| Key | Type | Meaning |
| --- | --- | --- |
| `title` | string | Required title of the observation. |
| `description` | string | Description of the observed issue. |
| `recommendation` | string | Recommended remediation for the observed issue. |
| `parser_severity` | string | Severity, see below. |
| `scanner_observation_id` | string | Identifier of the finding in the source scanner. |
| `vulnerability_id` | string | Vulnerability identifier, such as a CVE identifier. |
| `origin_component_name` | string | Name of the affected component. |
| `origin_component_version` | string | Version of the affected component. |
| `origin_component_name_version` | string | Name and version separated by `:`. |
| `origin_component_purl` | string | Package URL of the affected component. |
| `origin_component_cpe` | string | Common Platform Enumeration value of the affected component. |
| `origin_docker_image_name` | string | Name of the affected container image. |
| `origin_docker_image_tag` | string | Tag of the affected container image. |
| `origin_docker_image_name_tag` | string | Name and tag separated by `:`, optionally followed by `@` and the digest. |
| `origin_endpoint_url` | string | URL of the affected endpoint. |
| `origin_source_file` | string | Path of the affected source file. |
| `origin_source_line_start` | integer or numeric string | First affected line in the source file. |
| `origin_source_line_end` | integer or numeric string | Last affected line in the source file. |
| `cvss3_score` | number | CVSS 3 base score. |
| `cvss3_vector` | string | CVSS 3 vector. |
| `cwe` | integer | CWE identifier. |
| `scanner` | string | Name of the source scanner for the observation. |
| `reference` | string | URL with additional information about the finding. |
| `references` | list of strings | URLs with additional information about the finding. |

A file with an observation without `title` is rejected.
Numbers in string fields are stored as text.

Set `parser_severity` to one of `Critical`, `High`, `Medium`, `Low`, `None`, or `Unknown`.
Any other value is stored as `Unknown`.
If `parser_severity` is missing or `Unknown`, the severity is calculated from the CVSS 3 vector or score.
A valid `cvss3_vector` takes precedence over `cvss3_score`.

## References

The `reference` value is stored first, followed by the values from `references`.
Only non-empty strings are stored and duplicates are removed.
A single `references` string is treated as one reference.

## Evidence

The complete JSON object of each observation is stored as evidence with the name `Observation`.
Additional keys such as `request`, `response`, or `poc` are therefore preserved in the evidence.
The evidence is stored as uploaded, without redaction, and is visible to everyone with access to the product.
Do not include credentials, session cookies or other secrets.

## Scanner

Observations without `scanner` get the scanner `SecObserve`.
The `scanner` value of the first observation names the scanner of the import.

See [Import observations](../usage/import_observations.md) for upload options and how observations are resolved.
