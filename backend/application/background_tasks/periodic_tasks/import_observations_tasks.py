import logging
from collections import Counter
from datetime import datetime, timedelta
from typing import Any, Callable, NamedTuple, Optional
from uuid import uuid4

import requests
from django.conf import settings as django_settings
from django.db import InterfaceError, OperationalError
from django.utils import timezone
from huey import chord, crontab
from huey.api import Task
from huey.contrib.djhuey import HUEY, db_periodic_task, db_task, lock_task

from application.background_tasks.models import Periodic_Task
from application.background_tasks.services.crontab import crontab_in_time_zone
from application.background_tasks.services.task_base import (
    PeriodicTaskError,
    delete_older_task_entries,
    so_periodic_task,
)
from application.background_tasks.types import Status
from application.commons import settings_static
from application.commons.models import Settings
from application.import_observations.models import Api_Configuration, Product
from application.import_observations.scanners.osv_scanner import (
    OSVScanner,
    release_run_cache,
)
from application.import_observations.scanners.vulnerablecode_scanner import (
    VulnerableCodeScanner,
)
from application.import_observations.services.import_observations import (
    ApiImportParameters,
    api_import_observations,
)
from application.import_observations.services.osv_delta_scan import (
    get_changed_product_ids,
    get_component_index,
    read_changed_records,
)
from application.import_observations.services.uploaded_file import (
    retry_uploaded_files,
)
from application.notifications.services.send_notifications_exception import (
    send_task_exception_notification,
)
from application.notifications.services.tasks import handle_task_exception

logger = logging.getLogger("secobserve.import_observations")

# Below the default priority 0 of all other tasks, so that they are not queued behind the scans of all products
OSV_SCAN_PRIORITY = -1
# Scans still queued by then are dropped, so that the scans of two nightly runs don't pile up
OSV_SCAN_EXPIRES = timedelta(hours=20)
OSV_SCAN_TASK_NAME = "Scan products with OSV"
# Key of the run whose summary is still missing, in the key-value store of Huey
OSV_SCAN_RUN_KEY = "osv_scan_run"
OSV_SCAN_MAX_LISTED_FAILURES = 20
OSV_IMPORT_TASK_NAME = "Import observations from API configurations, OSV and VulnerableCode"
OSV_DELTA_SCAN_TASK_NAME = "Scan products with changed OSV vulnerabilities"
# Watermark, rows read by the last delta scan and products it couldn't scan, in the key-value store of Huey
OSV_DELTA_SCAN_KEY = "osv_delta_scan"
# Rows can enter the change list of the OSV bucket later than their modified timestamp
OSV_DELTA_SCAN_OVERLAP = timedelta(hours=1)
# Older changes are covered by the nightly scan
OSV_DELTA_SCAN_MAX_PERIOD = timedelta(days=1)
# A value of the key-value store is a BLOB of 64 KB on MySQL, a row takes about 55 bytes
OSV_DELTA_SCAN_MAX_STORED_ROWS = 500
# Stored in the same value with up to 10 bytes each, those beyond the limit are left to the nightly scan
OSV_DELTA_SCAN_MAX_STORED_PRODUCTS = 3000
# The ecosystems with the fewest changes come first, those beyond the limit are left to the nightly scan
OSV_DELTA_SCAN_MAX_RECORDS = 5000
# The periodic task is locked while it runs and starts hourly
OSV_DELTA_SCAN_MAX_DURATION = timedelta(minutes=45)
# Start of transient errors and whether they have been notified, an outage is notified once
OSV_DELTA_SCAN_OUTAGE_KEY = "osv_delta_scan_outage"
OSV_DELTA_SCAN_MAX_SILENT_OUTAGE = timedelta(hours=6)

# Watermark, rows of the last hour, ids of the products to be scanned again by the next run, longest waiting first,
# ids of those products that have failed with a transient error or whose scan was interrupted
DeltaScanState = tuple[datetime, frozenset[tuple[str, datetime]], tuple[int, ...], frozenset[int]]


class OSVScanRun(NamedTuple):
    run_id: str
    start_time: datetime
    product_count: int


@db_periodic_task(
    crontab_in_time_zone(
        minute=settings_static.api_import_crontab_minute,
        hour=settings_static.api_import_crontab_hour,
    )
)
@so_periodic_task(OSV_IMPORT_TASK_NAME)
def task_api_import() -> str:
    message, api_imports_failed = _import_api()
    # Before the OSV scans are enqueued, so that both scanners don't import into the same product at the same time
    message, vulnerablecode_imports_failed = _import_vulnerablecode(message)
    message = _enqueue_osv_scans(message)

    if api_imports_failed + vulnerablecode_imports_failed > 0:
        # The imports of the other products have been executed, but the task has to be
        # marked as failed, so that the failures are not overlooked.
        raise PeriodicTaskError(message)

    return message


def _import_api() -> tuple[str, int]:
    message = ""
    api_imports_failed = 0

    settings = Settings.load()
    if not settings.feature_automatic_api_import:
        logger.info("API import is disabled in settings")
        message += "API import is disabled in settings."
    else:
        product_set = set()

        api_configurations = Api_Configuration.objects.filter(automatic_import_enabled=True)
        for api_configuration in api_configurations:
            product_set.add(api_configuration.product)
            try:
                service_name = (
                    api_configuration.automatic_import_service.name
                    if api_configuration.automatic_import_service
                    else ""
                )
                api_import_parameters = ApiImportParameters(
                    api_configuration=api_configuration,
                    branch=api_configuration.automatic_import_branch,
                    service_name=service_name,
                    docker_image_name_tag=api_configuration.automatic_import_docker_image_name_tag,
                    endpoint_url=api_configuration.automatic_import_endpoint_url,
                    kubernetes_cluster=api_configuration.automatic_import_kubernetes_cluster,
                    kubernetes_namespace="",
                    kubernetes_resource_type="",
                    kubernetes_resource_name="",
                )
                (
                    observations_new,
                    observations_updated,
                    observations_resolved,
                ) = api_import_observations(api_import_parameters)
                logger.info(
                    "API import - %s: %s new, %s updated, %s resolved",
                    api_configuration,
                    observations_new,
                    observations_updated,
                    observations_resolved,
                )
            except Exception as e:
                api_imports_failed += 1
                logger.exception("API import - %s: failed with exception", api_configuration)
                handle_task_exception(e, product=api_configuration.product)

        message += f"Imported observations for {len(product_set)} products from API configurations."
        if api_imports_failed > 0:
            message += f"\nAPI import failed for {api_imports_failed} configurations."

    return message, api_imports_failed


def _enqueue_osv_scans(message: str) -> str:
    settings = Settings.load()
    if not settings.feature_automatic_osv_scanning:
        logger.info("OSV scanning is disabled in settings")
        return message + "\nOSV scanning is disabled in settings."

    previous_run: Optional[OSVScanRun] = HUEY.get(OSV_SCAN_RUN_KEY, peek=True)
    if previous_run:
        # Its scans may still be queued, e.g. when the import has been started manually. A second run would
        # scan the same products at the same time.
        if timezone.now() - previous_run.start_time < OSV_SCAN_EXPIRES:
            logger.info("OSV scanning of the previous run is still in progress")
            return message + "\nOSV scanning of the previous run is still in progress."
        _report_unfinished_osv_scan_run(previous_run)

    product_ids = list(
        Product.objects.filter(osv_enabled=True, automatic_osv_scanning_enabled=True).values_list("pk", flat=True)
    )
    run_id = uuid4().hex
    start_time = timezone.now()
    HUEY.put(OSV_SCAN_RUN_KEY, OSVScanRun(run_id, start_time, len(product_ids)))
    # Huey runs the summary when every scan has returned or expired
    HUEY.enqueue(
        chord(
            [task_osv_scan_product.s(product_id, run_id) for product_id in product_ids],
            task_osv_scan_summary.s(run_id, start_time),
        )
    )

    return message + f"\nEnqueued OSV scanning for {len(product_ids)} products."


def _report_unfinished_osv_scan_run(run: OSVScanRun) -> None:
    message = (
        f"Did not finish, some scans of the {run.product_count} products were lost when the background tasks stopped."
    )
    _save_osv_scan_run(run.start_time, Status.STATUS_FAILURE, message, finished=False)
    # The failures of its finished scans are not known, the summary of the run has never been executed
    send_task_exception_notification(
        function="task_osv_scan_product",
        arguments=None,
        user=None,
        exception=PeriodicTaskError(f"OSV scanning: {message}"),
    )
    HUEY.delete(OSV_SCAN_RUN_KEY)


def flush_lost_osv_scan_run() -> bool:
    """Called when the container starts: a run whose summary has never been executed is lost."""
    run: Optional[OSVScanRun] = HUEY.get(OSV_SCAN_RUN_KEY, peek=True)
    if run is None:
        return False
    _report_unfinished_osv_scan_run(run)
    return True


@db_task(
    priority=OSV_SCAN_PRIORITY,
    retries=django_settings.OSV_SCAN_RETRIES,
    retry_delay=django_settings.OSV_SCAN_RETRY_DELAY,
    retry_backoff=2,
    expires=OSV_SCAN_EXPIRES,
    context=True,
)
def task_osv_scan_product(product_id: int, run_id: str, task: Optional[Task] = None) -> Optional[str]:
    """Returns the failure of the last attempt, which the summary of the run reports"""
    product = None
    try:
        # The product may have been deleted or its scanning disabled since the task has been enqueued
        product = Product.objects.filter(pk=product_id, osv_enabled=True, automatic_osv_scanning_enabled=True).first()
        settings = Settings.load()
        if not product or not settings.feature_automatic_osv_scanning:
            logger.info("OSV scanning - product %s: not found or not enabled anymore", product_id)
            return None

        observations_new, observations_updated, observations_resolved = OSVScanner(run_id).scan_product(
            product, set_branch_last_import=settings.branch_housekeeping_automatic_scans_keep_active
        )
        logger.info(
            "OSV scanning - %s: %s new, %s updated, %s resolved",
            product,
            observations_new,
            observations_updated,
            observations_resolved,
        )
    except Exception as e:
        if task and task.retries and _is_transient(e):
            raise
        logger.exception("OSV scanning - %s: failed with exception", product or product_id)
        return f"{product or product_id}: {e}"

    return None


@db_task()
def task_osv_scan_summary(run_id: str, start_time: datetime, results: list[Any]) -> None:
    scanned = results.count(None)
    failures = [result for result in results if isinstance(result, str)]
    # Expired or revoked
    not_scanned = len(results) - scanned - len(failures)

    message = f"Scanned {scanned} of {len(results)} products"
    if failures:
        message += f", {len(failures)} failed"
    if not_scanned:
        message += f", {not_scanned} not scanned"
    _save_osv_scan_run(
        start_time, Status.STATUS_FAILURE if failures or not_scanned else Status.STATUS_SUCCESS, message + "."
    )

    if failures:
        failure_list = "\n".join(failures[:OSV_SCAN_MAX_LISTED_FAILURES])
        if len(failures) > OSV_SCAN_MAX_LISTED_FAILURES:
            failure_list += f"\n... and {len(failures) - OSV_SCAN_MAX_LISTED_FAILURES} more"
        send_task_exception_notification(
            function="task_osv_scan_product",
            arguments=None,
            user=None,
            exception=PeriodicTaskError(
                f"OSV scanning failed for {len(failures)} of {len(results)} products:\n{failure_list}"
            ),
        )

    run: Optional[OSVScanRun] = HUEY.get(OSV_SCAN_RUN_KEY, peek=True)
    if run and run.run_id == run_id:
        HUEY.delete(OSV_SCAN_RUN_KEY)

    release_run_cache(run_id)


@db_periodic_task(crontab(minute="30"))
@so_periodic_task(OSV_DELTA_SCAN_TASK_NAME)
def task_osv_delta_scan() -> str:
    settings = Settings.load()
    if not settings.feature_automatic_osv_scanning or not settings.feature_automatic_osv_delta_scanning:
        HUEY.delete(OSV_DELTA_SCAN_OUTAGE_KEY)
        return "OSV delta scanning is disabled in settings."
    if _is_nightly_osv_scanning_running():
        _leave_pending_products_to_nightly_scan()
        return "Skipped, the nightly OSV scanning is in progress."

    now = timezone.now()
    stored = _get_delta_scan_state()
    watermark = max(stored[0], now - OSV_DELTA_SCAN_MAX_PERIOD) if stored else now - OSV_DELTA_SCAN_MAX_PERIOD
    pending = stored[2] if stored else ()
    failed_before = stored[3] if stored else frozenset()

    try:
        rows, newest, record_count, products, message = _find_changed_products(
            watermark, stored[1] if stored else frozenset(), pending, failed_before
        )
    except Exception as e:
        if _is_transient(e):
            return _handle_transient_error(e, now)
        raise

    # A row from the future would stop the reading of all rows before it
    new_watermark = max(min(newest, now), watermark) if newest else watermark
    # Older rows are not read again
    stored_rows = frozenset(row for row in rows if row[1] >= new_watermark - OSV_DELTA_SCAN_OVERLAP)
    if len(stored_rows) > OSV_DELTA_SCAN_MAX_STORED_ROWS:
        # These rows are matched once more by the next run instead
        stored_rows = frozenset()

    def save_state(remaining: set[int], transient_failures: set[int]) -> None:
        HUEY.put(
            OSV_DELTA_SCAN_KEY,
            (
                new_watermark,
                stored_rows,
                tuple(product.pk for product in products if product.pk in remaining),
                frozenset(transient_failures & remaining),
            ),
        )

    return _scan_products(
        products,
        failed_before,
        settings=settings,
        now=now,
        record_count=record_count,
        note=message,
        save_state=save_state,
    )


def _find_changed_products(
    watermark: datetime,
    previous_rows: frozenset[tuple[str, datetime]],
    pending: tuple[int, ...],
    failed_before: frozenset[int],
) -> tuple[list[tuple[str, datetime]], Optional[datetime], int, list[Product], str]:
    """Returns the rows read, the newest modified timestamp, the number of new rows, the products to
    scan, and a message about what is left to the nightly scan."""
    index = get_component_index()
    directories = {ecosystem.split(":", 1)[0] for ecosystems in index.values() for ecosystem in ecosystems}
    rows, newest = read_changed_records(watermark - OSV_DELTA_SCAN_OVERLAP, directories)
    new_rows = [row for row in rows if row not in previous_rows]
    selected_count = 0
    left_directories: list[str] = []
    counts = Counter(path.partition("/")[0] for path, _ in new_rows)
    for directory, count in sorted(counts.items(), key=lambda item: (item[1], item[0])):
        if selected_count + count > OSV_DELTA_SCAN_MAX_RECORDS:
            left_directories.append(directory)
        else:
            selected_count += count
    selected_rows = [row for row in rows if row[0].partition("/")[0] not in left_directories]

    new_paths = [row[0] for row in selected_rows if row not in previous_rows]
    product_ids = get_changed_product_ids(new_paths, index) | set(pending)
    products = list(Product.objects.filter(pk__in=product_ids, osv_enabled=True, automatic_osv_scanning_enabled=True))
    message = (
        f"Left {len(new_rows) - selected_count} changed OSV records of {', '.join(sorted(left_directories))} "
        "to the nightly scan."
        if left_directories
        else ""
    )

    # The products waiting longest must not be overtaken, products that failed before must not block the others
    position = {pk: i for i, pk in enumerate(pending)}
    products.sort(
        key=lambda product: (product.pk in failed_before, position.get(product.pk, len(position)), product.pk)
    )
    if len(products) > OSV_DELTA_SCAN_MAX_STORED_PRODUCTS:
        message += f" Left {len(products) - OSV_DELTA_SCAN_MAX_STORED_PRODUCTS} products to the nightly scan."
    return selected_rows, newest, selected_count, products[:OSV_DELTA_SCAN_MAX_STORED_PRODUCTS], message.lstrip()


def _get_delta_scan_state() -> Optional[DeltaScanState]:
    stored = HUEY.get(OSV_DELTA_SCAN_KEY, peek=True)
    if stored and len(stored) == 3:
        # The state stored by older versions has no failed products
        return stored[0], stored[1], tuple(stored[2]), frozenset()
    return stored


def _leave_pending_products_to_nightly_scan() -> None:
    stored = _get_delta_scan_state()
    if stored and stored[2]:
        HUEY.put(OSV_DELTA_SCAN_KEY, (stored[0], stored[1], (), frozenset()))
    HUEY.delete(OSV_DELTA_SCAN_OUTAGE_KEY)


def _handle_transient_error(e: Exception, now: datetime, product: Optional[Product] = None) -> str:
    """The next run tries again. Only an outage that lasts is notified, once, because the administrators can
    only act on a blocked access, the nightly scan covers all products anyway."""
    outage_start, notified = HUEY.get(OSV_DELTA_SCAN_OUTAGE_KEY, peek=True) or (now, False)
    error = f"{e}, while scanning {product}" if product else str(e)
    if not notified and now - outage_start >= OSV_DELTA_SCAN_MAX_SILENT_OUTAGE:
        HUEY.put(OSV_DELTA_SCAN_OUTAGE_KEY, (outage_start, True))
        if not isinstance(e, requests.RequestException):
            hint = "Check the connection to the database."
        elif product:
            hint = "Check that SecObserve can reach api.osv.dev."
        else:
            hint = "Check that SecObserve can reach storage.googleapis.com and api.osv.dev."
        raise PeriodicTaskError(
            f"OSV delta scanning has failed with transient errors since {outage_start:%Y-%m-%d %H:%M} UTC, "
            f"the last one is: {error}\n{hint} "
            "The nightly scan still covers all products, there is no further notification for this outage."
        ) from e

    HUEY.put(OSV_DELTA_SCAN_OUTAGE_KEY, (outage_start, notified))
    return f"Skipped after a transient error: {error}"


def _scan_products(
    products: list[Product],
    failed_before: frozenset[int],
    *,
    settings: Settings,
    now: datetime,
    record_count: int,
    note: str,
    save_state: Callable[[set[int], set[int]], None],
) -> str:
    remaining = {product.pk for product in products}
    scanned = 0
    failed = 0
    previous_transient = False
    transient_failures = set(failed_before)
    scanner = OSVScanner()
    for product_id in [product.pk for product in products]:
        # Narrows the overlap with the nightly scans, a nightly scan of the current product can still run in parallel
        if _is_nightly_osv_scanning_running():
            save_state(set(), set())
            HUEY.delete(OSV_DELTA_SCAN_OUTAGE_KEY)
            return "Stopped, the nightly OSV scanning has started."
        if timezone.now() - now >= OSV_DELTA_SCAN_MAX_DURATION:
            break
        # The product may have been deleted or its scanning disabled since the run has started
        product = Product.objects.filter(pk=product_id, osv_enabled=True, automatic_osv_scanning_enabled=True).first()
        if not product:
            remaining.discard(product_id)
            continue
        # If this scan kills the process, the product counts as failed, so that it doesn't block the others in every run
        save_state(remaining - (failed_before & {product.pk}), transient_failures | {product.pk})
        try:
            scanner.scan_product(
                product, set_branch_last_import=settings.branch_housekeeping_automatic_scans_keep_active
            )
            scanned += 1
            previous_transient = False
            remaining.discard(product.pk)
        except Exception as e:
            if not _is_transient(e):
                failed += 1
                previous_transient = False
                remaining.discard(product.pk)
                logger.exception("OSV delta scanning - %s: failed with exception", product)
                handle_task_exception(e, product=product)
            elif product.pk in failed_before and not previous_transient:
                # Failed again, the nightly scan covers it and reports errors that persist
                remaining.discard(product.pk)
                previous_transient = True
                logger.warning("OSV delta scanning - %s: left to the nightly scan, %s", product, e)
            elif not scanned or previous_transient:
                # Nothing has worked since the last transient error, OSV or the database may not be available
                transient_failures.add(product.pk)
                save_state(remaining, transient_failures)
                message = _handle_transient_error(e, now, product)
                if failed:
                    raise PeriodicTaskError(message + f"\nOSV scanning failed for {failed} products.") from e
                return message
            else:
                # Scanned again by the next run, after the products with new changes
                transient_failures.add(product.pk)
                previous_transient = True

    save_state(remaining, transient_failures)
    HUEY.delete(OSV_DELTA_SCAN_OUTAGE_KEY)

    message = f"Read {record_count} changed OSV records, scanned {scanned} products."
    if remaining:
        message += f" {len(remaining)} products are scanned by the next run."
    message += f" {note}" if note else ""
    if failed:
        raise PeriodicTaskError(message + f"\nOSV scanning failed for {failed} products.")
    return message


def _is_nightly_osv_scanning_running() -> bool:
    # The nightly task imports from the APIs and VulnerableCode before it enqueues the OSV scans
    return (
        HUEY.get(OSV_SCAN_RUN_KEY, peek=True) is not None
        or Periodic_Task.objects.filter(task=OSV_IMPORT_TASK_NAME, status=Status.STATUS_RUNNING).exists()
    )


def _save_osv_scan_run(start_time: datetime, status: str, message: str, finished: bool = True) -> None:
    Periodic_Task.objects.create(
        task=OSV_SCAN_TASK_NAME,
        start_time=start_time,
        duration=(timezone.now() - start_time) / timedelta(milliseconds=1) if finished else None,
        status=status,
        message=message,
    )
    delete_older_task_entries(OSV_SCAN_TASK_NAME)


def _is_transient(e: Exception) -> bool:
    if isinstance(e, requests.HTTPError):
        return e.response is not None and (e.response.status_code == 429 or e.response.status_code >= 500)
    return isinstance(e, (requests.RequestException, OperationalError, InterfaceError))


def _import_vulnerablecode(message: str) -> tuple[str, int]:
    settings = Settings.load()
    if not settings.feature_automatic_vulnerablecode_scanning:
        logger.info("VulnerableCode scanning is disabled in settings")
        return message + "\nVulnerableCode scanning is disabled in settings.", 0

    if not settings.vulnerablecode_base_url:
        logger.info("VulnerableCode base URL is not set")
        return message + "\nVulnerableCode bade URL is not set.", 0

    vulnerablecode_imports_failed = 0
    vulnerablecode_scanner = VulnerableCodeScanner()
    products = Product.objects.filter(vulnerablecode_enabled=True, automatic_vulnerablecode_scanning_enabled=True)
    for product in products:
        try:
            (
                observations_new,
                observations_updated,
                observations_resolved,
            ) = vulnerablecode_scanner.scan_product(
                product, set_branch_last_import=settings.branch_housekeeping_automatic_scans_keep_active
            )
            logger.info(
                "VulnerableCode scanning - %s: %s new, %s updated, %s resolved",
                product,
                observations_new,
                observations_updated,
                observations_resolved,
            )
        except Exception as e:
            vulnerablecode_imports_failed += 1
            logger.exception("VulnerableCode scanning - %s: failed with exception", product)
            handle_task_exception(e, product=product)

    message += f"\nImported observations for {len(products)} products from VulnerableCode scanning."
    if vulnerablecode_imports_failed > 0:
        message += f"\nVulnerableCode scanning failed for {vulnerablecode_imports_failed} products."

    return message, vulnerablecode_imports_failed


# Not a so_periodic_task, that would write a Periodic_Task entry every five minutes
@db_periodic_task(crontab(minute="*/5"))
@lock_task("retry_uploaded_files")
def task_retry_uploaded_files() -> None:
    try:
        retry_uploaded_files()
    except Exception as e:
        handle_task_exception(e)
        raise
