import logging
import traceback
from datetime import datetime, timedelta
from typing import Any, Optional

from django.db import DatabaseError
from django.utils import timezone
from huey.contrib.djhuey import on_commit_task

from application.access_control.models import User
from application.access_control.services.current_user import get_current_user
from application.commons.models import Settings
from application.commons.services.functions import get_classname
from application.commons.services.log_message import format_log_message
from application.core.models import Product
from application.notifications.models import Notification
from application.notifications.services.send_notifications_base import (
    _get_email_to_addresses,
    _get_first_name,
    get_msteams_template,
    send_email_notification,
    send_msteams_notification,
    send_slack_notification,
)

logger = logging.getLogger("secobserve.notifications")

LAST_EXCEPTIONS: dict[str, datetime] = {}


@on_commit_task()
def send_email_notification_background(notification_email_to: str, subject: str, template: str, **kwargs: Any) -> None:
    try:
        send_email_notification(notification_email_to, subject, template, **kwargs)
    except Exception as e:
        logger.error(
            format_log_message(
                message=f"Error while sending email to {notification_email_to}",
                exception=e,
            )
        )


@on_commit_task()
def send_msteams_notification_background(webhook: str, template: str, **kwargs: Any) -> None:
    try:
        send_msteams_notification(webhook, template, **kwargs)
    except Exception as e:
        logger.error(
            format_log_message(
                message=f"Error while calling MS Teams webhook {webhook}",
                exception=e,
            )
        )


@on_commit_task()
def send_slack_notification_background(webhook: str, template: str, **kwargs: Any) -> None:
    try:
        send_slack_notification(webhook, template, **kwargs)
    except Exception as e:
        logger.error(
            format_log_message(
                message=f"Error while calling Slack webhook {webhook}",
                exception=e,
            )
        )


def send_exception_notification(exception: Exception) -> None:
    settings = Settings.load()

    if _ratelimit_exception(exception):
        email_to_adresses = _get_email_to_addresses(settings.exception_email_to)
        if email_to_adresses and settings.email_from:
            for notification_email_to in email_to_adresses:
                first_name = _get_first_name(notification_email_to)
                send_email_notification_background(
                    notification_email_to,
                    f'Exception "{get_classname(exception)}" has occurred',
                    "email/exception.tpl",
                    exception_class=get_classname(exception),
                    exception_message=str(exception),
                    exception_trace=_get_stack_trace(exception, False),
                    date_time=timezone.now(),
                    first_name=first_name,
                )

        if settings.exception_ms_teams_webhook:
            template = get_msteams_template(settings.exception_ms_teams_webhook, "exception")
            send_msteams_notification_background(
                settings.exception_ms_teams_webhook,
                template,
                exception_class=get_classname(exception),
                exception_message=str(exception),
                exception_trace=_get_stack_trace(exception, True),
                date_time=timezone.now(),
            )

        if settings.exception_slack_webhook:
            send_slack_notification_background(
                settings.exception_slack_webhook,
                "slack/exception.tpl",
                exception_class=get_classname(exception),
                exception_message=str(exception),
                exception_trace=_get_stack_trace(exception, True),
                date_time=timezone.now(),
            )

        Notification.objects.create(
            **_get_notification_values(exception, is_task=False),
            user=get_current_user(),
            type=Notification.TYPE_EXCEPTION,
        )


def send_task_exception_notification(
    function: Optional[str],
    arguments: Optional[dict],
    user: Optional[User],
    exception: Exception,
    product: Optional[Product] = None,
) -> None:
    settings = Settings.load()

    if _ratelimit_exception(exception, function, arguments, is_task=True):
        email_to_adresses = _get_email_to_addresses(settings.exception_email_to)
        if email_to_adresses and settings.email_from:
            for notification_email_to in email_to_adresses:
                first_name = _get_first_name(notification_email_to)
                send_email_notification_background(
                    notification_email_to,
                    f'Exception "{get_classname(exception)}" has occurred in background task',
                    "email/task_exception.tpl",
                    function=function,
                    arguments=str(arguments),
                    user=user,
                    exception_class=get_classname(exception),
                    exception_message=str(exception),
                    exception_trace=_get_stack_trace(exception, False),
                    date_time=timezone.now(),
                    first_name=first_name,
                )

        if settings.exception_ms_teams_webhook:
            template = get_msteams_template(settings.exception_ms_teams_webhook, "task_exception")
            send_msteams_notification_background(
                settings.exception_ms_teams_webhook,
                template,
                function=function,
                arguments=str(arguments),
                user=user,
                exception_class=get_classname(exception),
                exception_message=str(exception),
                exception_trace=_get_stack_trace(exception, True),
                date_time=timezone.now(),
            )

        if settings.exception_slack_webhook:
            send_slack_notification_background(
                settings.exception_slack_webhook,
                "slack/task_exception.tpl",
                function=function,
                arguments=str(arguments),
                user=user,
                exception_class=get_classname(exception),
                exception_message=str(exception),
                exception_trace=_get_stack_trace(exception, True),
                date_time=timezone.now(),
            )

        observation = None

        if arguments:
            if not product:
                product = arguments.get("product")

            observation = arguments.get("observation")
            if observation and not product:
                product = observation.product

        Notification.objects.create(
            **_get_notification_values(exception, True, function, arguments),
            product=product,
            observation=observation,
            user=user,
            type=Notification.TYPE_TASK,
        )


def _get_notification_values(
    exception: Exception, is_task: bool, function: Optional[str] = None, arguments: Optional[dict] = None
) -> dict:
    values = {
        "name": f'Exception "{get_classname(exception)}" has occurred',
        "message": str(exception),
    }
    if is_task:
        values["function"] = str(function)
        values["arguments"] = _get_arguments_string(arguments)
    return values


def _ratelimit_exception(
    exception: Exception,
    function: Optional[str] = None,
    arguments: Optional[dict] = None,
    is_task: bool = False,
) -> bool:
    settings = Settings.load()

    if settings.exception_rate_limit == 0:
        return True

    notification_type = Notification.TYPE_TASK if is_task else Notification.TYPE_EXCEPTION
    notification_values = _get_notification_values(exception, is_task, function, arguments)

    # Two processes checking in the same instant can both notify, a lock would be needed to prevent that
    try:
        return not Notification.objects.filter(
            type=notification_type,
            created__gte=timezone.now() - timedelta(seconds=settings.exception_rate_limit),
            **notification_values,
        ).exists()
    except DatabaseError:
        # Without the database the limit can only be kept per process
        key = "/".join([notification_type, *notification_values.values()])
        return _ratelimit_exception_in_process(key, settings.exception_rate_limit)


def _ratelimit_exception_in_process(key: str, exception_rate_limit: int) -> bool:
    now = timezone.now()
    last_datetime = LAST_EXCEPTIONS.get(key)
    if last_datetime and (now - last_datetime).total_seconds() < exception_rate_limit:
        return False

    LAST_EXCEPTIONS[key] = now
    return True


def _get_stack_trace(exc: Exception, format_as_code: bool) -> str:
    delimiter = ""
    stack_trace = delimiter.join(traceback.format_tb(exc.__traceback__))

    if stack_trace and format_as_code:
        stack_trace = f"```\n{stack_trace}\n```"

    return stack_trace


def _get_arguments_string(arguments: Optional[dict]) -> str:
    if arguments:
        return str(arguments)
    return ""
