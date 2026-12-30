from typing import Optional

from huey.contrib.djhuey import on_commit_task
from jira.exceptions import JIRAError
from requests.exceptions import RequestException

from application.access_control.models import User
from application.access_control.services.current_user import get_current_user
from application.commons.services.connection_error import get_connection_error_message
from application.core.models import Observation, Product
from application.core.types import Severity, Status
from application.issue_tracker.issue_trackers.base_issue_tracker import (
    BaseIssueTracker,
    Issue,
)
from application.issue_tracker.issue_trackers.github_issue_tracker import (
    GitHubIssueTracker,
)
from application.issue_tracker.issue_trackers.gitlab_issue_tracker import (
    GitLabIssueTracker,
)
from application.issue_tracker.issue_trackers.jira_issue_tracker import JiraIssueTracker
from application.issue_tracker.types import Issue_Tracker
from application.notifications.services.tasks import handle_task_exception


def push_observations_to_issue_tracker(product: Product, observations: set[Observation]) -> None:
    if product.issue_tracker_active:
        for observation in observations:
            push_observation_to_issue_tracker(observation, get_current_user())


def push_observation_to_issue_tracker(observation: Observation, user: Optional[User]) -> None:
    if observation.product.issue_tracker_active and observation.branch == observation.product.repository_default_branch:
        _push_observation_to_issue_tracker_background(observation, user)


@on_commit_task()
def _push_observation_to_issue_tracker_background(observation: Observation, user: User) -> None:
    try:
        issue_tracker = issue_tracker_factory(observation.product)
        # The observation is a copy from the time of queueing, an earlier task might have changed these fields
        observation.refresh_from_db(fields=["issue_tracker_issue_id", "issue_tracker_issue_closed"])
        issue = _get_issue(observation, issue_tracker)

        # If the issue_tracker_issue_id is set but the issue does not exist, remove the id
        if observation.issue_tracker_issue_id and not issue:
            observation.issue_tracker_issue_id = ""
            observation.save(update_fields=["issue_tracker_issue_id", "modified"])

        if observation.current_status in Status.STATUS_ACTIVE:
            if observation.product.issue_tracker_minimum_severity:
                numerical_minimum_severity = Severity.NUMERICAL_SEVERITIES.get(
                    observation.product.issue_tracker_minimum_severity, 99
                )
            else:
                numerical_minimum_severity = 99

            if observation.numerical_severity <= numerical_minimum_severity:
                if issue:
                    issue_tracker.update_issue(observation, issue)
                    if observation.issue_tracker_issue_closed:
                        observation.issue_tracker_issue_closed = False
                        observation.save(update_fields=["issue_tracker_issue_closed", "modified"])
                else:
                    issue_id = issue_tracker.create_issue(observation)
                    observation.issue_tracker_issue_id = issue_id
                    observation.issue_tracker_issue_closed = False
                    observation.save(update_fields=["issue_tracker_issue_id", "issue_tracker_issue_closed", "modified"])
            else:
                if issue and not observation.issue_tracker_issue_closed:
                    issue_tracker.close_issue(observation, issue)
                    observation.issue_tracker_issue_closed = True
                    observation.save(update_fields=["issue_tracker_issue_closed", "modified"])
        else:
            if issue:
                issue_tracker.close_issue(observation, issue)
                observation.issue_tracker_issue_closed = True
                observation.save(update_fields=["issue_tracker_issue_closed", "modified"])
    except Exception as e:
        handle_task_exception(_get_notification_exception(e), user)
        raise


def push_deleted_observation_to_issue_tracker(product: Product, issue_id: Optional[str], user: Optional[User]) -> None:
    if product.issue_tracker_active and issue_id:
        _push_deleted_observation_to_issue_tracker_background(product, issue_id, user)


@on_commit_task()
def _push_deleted_observation_to_issue_tracker_background(
    product: Product, issue_id: str, user: Optional[User]
) -> None:
    try:
        issue_tracker = issue_tracker_factory(product)
        issue = issue_tracker.get_issue(product, issue_id)
        if issue:
            issue_tracker.close_issue_for_deleted_observation(product, issue)
    except Exception as e:
        handle_task_exception(_get_notification_exception(e), user)
        raise


class IssueTrackerError(Exception):
    pass


def _get_notification_exception(exception: Exception) -> Exception:
    # The notification for the exception can be seen by the members of the product. The text of a connection error
    # is replaced, it would tell them about the network of the backend otherwise. Huey still logs the original one.
    if isinstance(exception, (RequestException, JIRAError)):
        message = get_connection_error_message("Cannot access issue tracker", exception)
        return IssueTrackerError(message).with_traceback(exception.__traceback__)

    return exception


def issue_tracker_factory(product: Product, with_communication: bool = True) -> BaseIssueTracker:
    if product.issue_tracker_type == Issue_Tracker.ISSUE_TRACKER_GITHUB:
        return GitHubIssueTracker()

    if product.issue_tracker_type == Issue_Tracker.ISSUE_TRACKER_GITLAB:
        return GitLabIssueTracker()

    if product.issue_tracker_type == Issue_Tracker.ISSUE_TRACKER_JIRA:
        return JiraIssueTracker(product=product, with_communication=with_communication)

    raise ValueError(f"Unknown issue tracker type: {product.issue_tracker_type}")


def _get_issue(observation: Observation, issue_tracker: BaseIssueTracker) -> Optional[Issue]:
    if observation.issue_tracker_issue_id:
        issue = issue_tracker.get_issue(observation.product, observation.issue_tracker_issue_id)
    else:
        issue = None
    return issue
