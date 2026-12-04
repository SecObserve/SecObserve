import json
from urllib.parse import quote

from django.db import transaction
from huey.contrib.djhuey import on_commit_task

from application.access_control.services.current_user import get_current_user
from application.commons.models import Settings
from application.commons.services.functions import get_base_url_frontend
from application.core.models import Observation
from application.core.types import Severity, Status
from application.notifications.models import Notification, Observation_Title_Notified
from application.notifications.services.send_notifications_base import (
    _get_email_to_addresses,
    _get_first_name,
    get_msteams_template,
    send_email_notification,
    send_msteams_notification,
    send_slack_notification,
)
from application.notifications.services.tasks import handle_task_exception


@on_commit_task()
def send_observation_title_notification(observation: Observation) -> None:
    try:
        settings = Settings.load()

        observation_title_notification_min_severity = settings.observation_title_notification_min_severity
        observation_title_notification_numerical_min_severity = (
            Severity.NUMERICAL_SEVERITIES.get(observation_title_notification_min_severity)
            if observation_title_notification_min_severity
            else None
        )
        observation_title_notification_statuses = settings.observation_title_notification_statuses
        observation_title_notification_min_priority = settings.observation_title_notification_min_priority
        observation_title_notification_parser_type = settings.observation_title_notification_parser_type

        if (
            (  # pylint: disable=too-many-boolean-expressions
                observation_title_notification_numerical_min_severity
                or observation_title_notification_statuses
                or observation_title_notification_min_priority
                or observation_title_notification_parser_type
            )
            and (
                not observation_title_notification_numerical_min_severity
                or observation.numerical_severity <= observation_title_notification_numerical_min_severity
            )
            and (
                (
                    observation_title_notification_statuses
                    and observation.current_status in observation_title_notification_statuses
                )
                or (not observation_title_notification_statuses and observation.current_status in Status.STATUS_ACTIVE)
            )
            and (
                not observation_title_notification_min_priority
                or (
                    observation.current_priority
                    and observation.current_priority <= observation_title_notification_min_priority
                )
            )
            and (
                not observation_title_notification_parser_type
                or observation.parser.type == observation_title_notification_parser_type
            )
        ):
            # Several tasks for one title can run at the same time, e.g. an import of observations with the same title.
            # The lock makes them wait for each other, so only the first one sends the notification.
            with transaction.atomic():
                observation_title_notified, new_notification = (
                    Observation_Title_Notified.objects.select_for_update().get_or_create(title=observation.title)
                )

                if (
                    observation.current_severity != observation_title_notified.severity
                    or observation.current_status != observation_title_notified.status
                    or observation.current_priority != observation_title_notified.priority
                ):
                    first_line = (
                        f'New notification for observation title "{observation.title}"'
                        if new_notification
                        else f'Change in observation title "{observation.title}"'
                    )

                    # Encoded, a title with ", > or | must not break the JSON filter or a Slack link
                    observation_filter = json.dumps(
                        {"current_status": ["Open", "Affected", "In review"], "title": observation.title},
                        separators=(",", ":"),
                    )
                    url = get_base_url_frontend() + "#/observations?filter=" + quote(observation_filter, safe="")

                    _send_observation_title_notifications(settings, observation, first_line, url)

                    observation_title_notified.severity = observation.current_severity
                    observation_title_notified.status = observation.current_status
                    observation_title_notified.priority = observation.current_priority
                    observation_title_notified.save()
    except Exception as e:
        handle_task_exception(e)
        raise


def _send_observation_title_notifications(
    settings: Settings, observation: Observation, first_line: str, url: str
) -> None:
    email_to_addresses = _get_email_to_addresses(settings.observation_title_notification_email_to)
    if email_to_addresses and settings.email_from:
        for email_to_address in email_to_addresses:
            first_name = _get_first_name(email_to_address)
            send_email_notification(
                email_to_address,
                first_line,
                "email/observation_title.tpl",
                observation=observation,
                url=url,
                first_line=first_line,
                first_name=first_name,
            )

    if settings.observation_title_notification_ms_teams_webhook:
        template = get_msteams_template(settings.observation_title_notification_ms_teams_webhook, "observation_title")
        send_msteams_notification(
            settings.observation_title_notification_ms_teams_webhook,
            template,
            observation=observation,
            url=url,
            first_line=first_line,
        )

    if settings.observation_title_notification_slack_webhook:
        send_slack_notification(
            settings.observation_title_notification_slack_webhook,
            "slack/observation_title.tpl",
            observation=observation,
            url=url,
            first_line=first_line,
        )

    Notification.objects.create(
        name=first_line,
        user=get_current_user(),
        type=Notification.TYPE_OBSERVATION_TITLE,
    )
