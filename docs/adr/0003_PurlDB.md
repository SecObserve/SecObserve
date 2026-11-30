# PurlDB

## Context

[ADR 0002](0002_ScanCode.io.md) planned a spike to see if an instance of PurlDB helps to get better information together with the ScanCode.io integration.

PurlDB is a database of package metadata (licenses, copyrights, download URLs, checksums etc.), identified by Package URLs (PURLs). Components found by ScanCode.io often have incomplete metadata, especially when they are detected from manifests or lock files only.

## Considered options

1. SecObserve calls the PurlDB API directly to enrich the components of a product / branch.
2. ScanCode.io enriches the packages with PurlDB data before SecObserve imports the results.

## Decision

ScanCode.io already has the add-on pipeline `enrich_with_purldb`, which enriches the discovered packages with data from PurlDB. It is used by setting `PURLDB_URL` in the ScanCode.io configuration (the development setup uses the public instance `https://public.purldb.io/`) and adding the pipeline to a ScanCode.io project. The enriched data is then part of the results that SecObserve imports anyway.

Therefore no integration of PurlDB in SecObserve is necessary. Organisations who want to be independent from the public instance can run their own PurlDB and point ScanCode.io to it.
