import csv
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Optional

import requests
from packageurl import PackageURL

from application.core.models import Branch, Product
from application.import_observations.parsers.osv.parser import (
    OSVParser,
    create_osv_session,
)
from application.licenses.models import License_Component

OSV_BUCKET_URL = "https://storage.googleapis.com/osv-vulnerabilities"
OSV_MODIFIED_CSV_URL = f"{OSV_BUCKET_URL}/modified_id.csv"
OSV_RECORD_WORKERS = 8

logger = logging.getLogger("secobserve.import_observations")

# Normalized package name -> OSV ecosystem -> ids of the products with such a component
ComponentIndex = dict[str, dict[str, set[int]]]


def get_component_index() -> ComponentIndex:
    products = {
        product.pk: product
        for product in Product.objects.filter(osv_enabled=True, automatic_osv_scanning_enabled=True).only(
            "pk", "osv_linux_distribution", "osv_linux_release"
        )
    }
    branches = {
        branch.pk: branch
        for branch in Branch.objects.filter(product__in=list(products)).only(
            "pk", "osv_linux_distribution", "osv_linux_release"
        )
    }

    parser = OSVParser()
    index: ComponentIndex = {}
    # Most purls are used by many products, each one is resolved once per OSV Linux distribution
    resolved: dict[tuple[str, ...], Optional[tuple[str, str]]] = {}
    components = (
        License_Component.objects.filter(product__in=list(products))
        .exclude(component_purl="")
        .values_list("product_id", "branch_id", "component_purl")
    )
    for product_id, branch_id, purl in components.iterator():
        product = products[product_id]
        branch = branches.get(branch_id)
        key = (
            purl,
            product.osv_linux_distribution,
            product.osv_linux_release,
            branch.osv_linux_distribution if branch else "",
            branch.osv_linux_release if branch else "",
        )
        if key not in resolved:
            resolved[key] = _resolve_component(parser, purl, product, branch)
        package = resolved[key]
        if package:
            ecosystem, package_name = package
            index.setdefault(package_name, {}).setdefault(ecosystem, set()).add(product_id)

    return index


def _resolve_component(
    parser: OSVParser, purl: str, product: Product, branch: Optional[Branch]
) -> Optional[tuple[str, str]]:
    """Returns the OSV ecosystem and the normalized package name, None if the component can't be matched."""
    try:
        parsed_purl = PackageURL.from_string(purl)
    except ValueError:
        return None
    ecosystem = parser.get_osv_ecosystem(parsed_purl, product, branch)
    if not ecosystem:
        return None
    return ecosystem, _normalize_package_name(ecosystem, parser.get_package_name(parsed_purl, ecosystem))


def read_changed_records(
    cutoff: datetime, directories: set[str]
) -> tuple[list[tuple[str, datetime]], Optional[datetime]]:
    """Returns the (path, modified) rows of the given directories since the cutoff, and the newest modified
    timestamp of all directories."""
    rows: list[tuple[str, datetime]] = []
    newest: Optional[datetime] = None

    with requests.get(OSV_MODIFIED_CSV_URL, timeout=120, stream=True) as response:
        response.raise_for_status()
        response.encoding = "utf-8"
        # Rows are "<modified>,<directory>/<id>" without a header, newest first
        for row in csv.reader(response.iter_lines(decode_unicode=True)):
            if len(row) < 2:
                continue
            try:
                modified = datetime.fromisoformat(row[0])
            except ValueError:
                continue
            if modified.tzinfo is None:
                modified = modified.replace(tzinfo=UTC)
            if modified < cutoff:
                break

            newest = max(newest, modified) if newest else modified
            if row[1].split("/", 1)[0] in directories:
                rows.append((row[1], modified))

    return rows, newest


def get_changed_product_ids(record_paths: list[str], index: ComponentIndex) -> set[int]:
    product_ids: set[int] = set()

    with create_osv_session(read_retries=1) as session:
        with ThreadPoolExecutor(max_workers=OSV_RECORD_WORKERS) as executor:
            # Matched in the worker, so that only the small results wait for a slow download before them
            for record_product_ids in executor.map(
                lambda path: _get_record_product_ids(session, path, index), record_paths
            ):
                product_ids |= record_product_ids

    return product_ids


def _get_record_product_ids(session: requests.Session, path: str, index: ComponentIndex) -> set[int]:
    record = _read_record(session, path)
    try:
        return _get_affected_product_ids(record, index)
    except (AttributeError, TypeError) as e:
        # A record with an unexpected structure, the nightly scan covers it
        logger.warning("OSV delta scanning - %s: skipped, %s", path, e)
        return set()


def _read_record(session: requests.Session, path: str) -> dict:
    url = f"{OSV_BUCKET_URL}/{path}.json"
    try:
        response = session.get(url, timeout=60)
    except requests.exceptions.ChunkedEncodingError:
        # The retries of the session don't cover a body that breaks off while it is read
        response = session.get(url, timeout=60)

    # 5xx and 429 are raised, the caller retries the whole run later
    if response.status_code < 500 and response.status_code != 429:
        try:
            response.raise_for_status()
            record = response.json()
            if isinstance(record, dict):
                return record
            raise ValueError("the record is no JSON object")
        except (requests.HTTPError, ValueError) as e:
            # Also a record removed after the change list has been written, the nightly scan covers it
            logger.warning("OSV delta scanning - %s: skipped, %s", url, e)
            return {}

    response.raise_for_status()
    return {}


def _get_affected_product_ids(record: dict, index: ComponentIndex) -> set[int]:
    product_ids: set[int] = set()

    for affected in record.get("affected") or []:
        package = affected.get("package") or {}
        ecosystem = package.get("ecosystem", "")
        package_name = package.get("name", "")
        if not ecosystem or not package_name:
            continue

        # The same comparison as OSVParser._get_affected_ecosystems, the ecosystem of a component can be a prefix
        for component_ecosystem, ecosystem_product_ids in index.get(
            _normalize_package_name(ecosystem, package_name), {}
        ).items():
            if ecosystem.startswith(component_ecosystem):
                product_ids |= ecosystem_product_ids

    return product_ids


def _normalize_package_name(ecosystem: str, package_name: str) -> str:
    package_name = package_name.lower()
    if ecosystem == "PyPI":
        # PEP 503, PyPI treats runs of "-", "_" and "." as equal
        return re.sub(r"[-_.]+", "-", package_name)
    return package_name
