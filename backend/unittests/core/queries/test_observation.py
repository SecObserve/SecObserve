from unittest.mock import patch

from application.core.models import Branch, Observation_Log
from application.core.queries.observation import (
    count_active_observations_by_priority,
    count_active_observations_by_product_and_priority,
    get_observation_log_by_id_for_update,
)
from application.core.types import Status
from unittests.base_test_case import BaseTestCase
from unittests.core.observation_fixtures import ObservationFixtureMixin


class TestCountActiveObservationsByPriority(ObservationFixtureMixin, BaseTestCase):
    def test_count_by_priority_only_active_on_default_branch(self):
        other = Branch.objects.create(product=self.product_1, name="other")
        self._observation("p1", priority=1)
        self._observation("p1 again", priority=1)
        self._observation("p2", priority=2)
        self._observation("no priority")
        self._observation("resolved", priority=1, status=Status.STATUS_RESOLVED)
        self._observation("other branch", priority=1, branch=other)

        self.assertEqual(count_active_observations_by_priority(self.product_1), {1: 2, 2: 1})
        self.assertEqual(count_active_observations_by_priority(self.product_1, other), {1: 1})

    def test_count_by_product_and_priority(self):
        self._observation("p1", priority=1)

        counts = count_active_observations_by_product_and_priority([self.product_1])

        self.assertEqual(counts, {self.product_1.pk: {1: 1}})


class TestGetObservationLogByIdForUpdate(BaseTestCase):
    @patch("application.core.models.Observation_Log.objects.select_for_update")
    def test_log_is_locked(self, select_for_update_mock):
        # SQLite ignores select_for_update(), so concurrent approvals cannot be exercised here
        observation_log = Observation_Log(pk=1)
        select_for_update_mock.return_value.get.return_value = observation_log

        self.assertEqual(observation_log, get_observation_log_by_id_for_update(1))

        select_for_update_mock.return_value.get.assert_called_once_with(id=1)

    def test_missing_log(self):
        self.assertIsNone(get_observation_log_by_id_for_update(99999))
