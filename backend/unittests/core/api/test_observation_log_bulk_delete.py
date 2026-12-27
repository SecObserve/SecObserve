from django.utils import timezone
from rest_framework.test import APIClient

from application.access_control.models import User
from application.commons.services import global_request
from application.core.models import Observation, Observation_Log, Product
from application.core.types import Assessment_Status, Status
from application.import_observations.models import Parser
from unittests.base_test_case import BaseTestCase


class TestObservationLogBulkDelete(BaseTestCase):
    def tearDown(self) -> None:
        global_request._requests.clear()  # pylint: disable=protected-access
        super().tearDown()

    def test_only_own_assessments_that_need_approval_are_deleted(self) -> None:
        author = User.objects.create(username="bulk_delete_author@example.com")
        other_user = User.objects.create(username="bulk_delete_other@example.com")
        observation = Observation.objects.create(
            title="bulk_delete_observation",
            product=Product.objects.create(name="bulk_delete_product"),
            parser=Parser.objects.create(name="bulk_delete_parser"),
            parser_status=Status.STATUS_OPEN,
            import_last_seen=timezone.now(),
        )
        own_logs = {
            assessment_status: Observation_Log.objects.create(
                observation=observation, user=author, comment="own", assessment_status=assessment_status
            ).pk
            for assessment_status, _ in Assessment_Status.ASSESSMENT_STATUS_CHOICES
        }
        other_log = Observation_Log.objects.create(
            observation=observation,
            user=other_user,
            comment="other",
            assessment_status=Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL,
        )
        payload = {"observation_logs": [*own_logs.values(), other_log.pk]}
        remaining = set(payload["observation_logs"]) - {own_logs[Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL]}
        api_client = APIClient()
        api_client.force_authenticate(user=author)

        response = api_client.delete("/api/observation_logs/bulk_delete/", payload, format="json")

        self.assertEqual(200, response.status_code, response.data)
        self.assertEqual({"count": 1}, response.data)
        self.assertEqual(remaining, set(observation.observation_logs.values_list("pk", flat=True)))

        response = api_client.delete("/api/observation_logs/bulk_delete/", payload, format="json")

        self.assertEqual(400, response.status_code, response.data)
        self.assertEqual(remaining, set(observation.observation_logs.values_list("pk", flat=True)))
