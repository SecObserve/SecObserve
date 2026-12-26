from huey.contrib.djhuey import db_periodic_task

from application.audit_trail.services.audit_trail import delete_old_audit_events
from application.background_tasks.services.crontab import crontab_in_time_zone
from application.background_tasks.services.task_base import (
    PeriodicTaskError,
    so_periodic_task,
)
from application.commons import settings_static
from application.core.services.housekeeping import (
    housekeeping,
)
from application.core.services.product_invitation import expire_due_invitations
from application.core.services.risk_acceptance_expiry_task import (
    expire_risk_acceptances,
)
from application.import_observations.services.uploaded_file import (
    delete_old_uploaded_files,
    resolve_interrupted_transfers,
)
from application.notifications.services.housekeeping import (
    delete_old_webhook_deliveries,
    delete_orphaned_product_notifications,
)


@db_periodic_task(
    crontab_in_time_zone(
        minute=settings_static.branch_housekeeping_crontab_minute,
        hour=settings_static.branch_housekeeping_crontab_hour,
    )
)
@so_periodic_task("Housekeeping")
def task_housekeeping() -> str:
    message = housekeeping()
    message += f"\nDeleted {delete_orphaned_product_notifications()} orphaned product notifications."
    message += f"\nDeleted {delete_old_webhook_deliveries()} old webhook deliveries."
    message += f"\nDeleted {delete_old_audit_events()} old audit events."
    message += f"\nExpired {expire_due_invitations()} product invitations."
    # Only the log reports the rest, the message is cut after 255 characters
    resolve_interrupted_transfers()
    deleted_files, remaining_files = delete_old_uploaded_files()
    message += f"\nDeleted {deleted_files} old uploaded files."
    if remaining_files:
        # First, because the message is cut
        raise PeriodicTaskError(f"{remaining_files} old uploaded files could not be deleted, see log.\n{message}")
    return message


@db_periodic_task(
    crontab_in_time_zone(
        minute=settings_static.risk_acceptance_expiry_crontab_minute,
        hour=settings_static.risk_acceptance_expiry_crontab_hour,
    )
)
@so_periodic_task("Expire risk acceptances")
def task_expire_risk_acceptances() -> str:
    message = expire_risk_acceptances()
    return message
