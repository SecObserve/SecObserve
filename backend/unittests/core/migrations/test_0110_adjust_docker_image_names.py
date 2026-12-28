from importlib import import_module
from typing import Any
from unittest.mock import patch

from django.apps import apps
from django.test import TestCase
from django.utils import timezone

from application.access_control.models import User
from application.core.models import Observation, Observation_Log, Product, Service
from application.core.types import Observation_Log_Comment, Status
from application.import_observations.models import Parser
from application.import_observations.types import Parser_Source, Parser_Type

migration = import_module("application.core.migrations.0110_adjust_docker_image_names")

FIELDS = ("origin_docker_image_name", "origin_docker_image_tag", "origin_docker_image_digest", "identity_hash")


class TestAdjustDockerImageNames(TestCase):
    def setUp(self) -> None:
        self.product = Product.objects.create(name="product")
        self.service = Service.objects.create(product=self.product, name="service")
        self.parser = Parser.objects.create(name="parser", type=Parser_Type.TYPE_SCA, source=Parser_Source.SOURCE_FILE)

    def _create_observation(self, name_tag: str, **kwargs: Any) -> Observation:
        fields = {
            "title": "observation",
            "product": self.product,
            "parser": self.parser,
            "parser_status": Status.STATUS_OPEN,
            "import_last_seen": timezone.now(),
            "origin_service": self.service,
        }
        return Observation.objects.create(origin_docker_image_name_tag=name_tag, **(fields | kwargs))

    def _create_wrong_observation(self, name_tag: str, **kwargs: Any) -> Observation:
        observation = self._create_observation(name_tag, **kwargs)
        # Creating the observation has set the correct values
        Observation.objects.filter(pk=observation.pk).update(
            origin_docker_image_name=name_tag, origin_docker_image_tag="", identity_hash=f"old {observation.pk}"
        )
        return observation

    def _values(self) -> list[tuple]:
        return list(Observation.objects.order_by("id").values_list(*FIELDS, "modified"))

    def test_adjust_docker_image_names(self) -> None:
        # Name and tag as they have been stored before
        for number, (name_tag, old_name, old_tag) in enumerate(
            (
                ("registry:5000/app:1.2", "registry:5000/app:1.2", ""),
                ("registry:5000/app", "registry", "5000/app"),
                ("app:1.2@sha256:abc", "app:1.2@sha256:abc", ""),
                ("app@sha256:abc", "app@sha256", "abc"),
                ("app:sha256:abc", "app:sha256:abc", ""),
            )
        ):
            # Different files, so that they belong to different vulnerability checks
            observation = self._create_observation(name_tag, upload_filename=f"file_{number}")
            # Creating the observation has set the correct values
            Observation.objects.filter(pk=observation.pk).update(
                origin_docker_image_name=old_name,
                origin_docker_image_tag=old_tag,
                origin_docker_image_digest="",
                identity_hash="old",
            )
        unaffected = self._create_observation("registry/app:1.2")
        Observation.objects.filter(pk=unaffected.pk).update(identity_hash="unaffected")
        modified = list(Observation.objects.order_by("id").values_list("modified", flat=True))

        migration.adjust_docker_image_names(apps, None)

        values = self._values()
        self.assertEqual(
            [
                ("registry:5000/app", "1.2", ""),
                ("registry:5000/app", "", ""),
                ("app", "1.2", "sha256:abc"),
                ("app", "", "sha256:abc"),
                ("app", "sha256:abc", ""),
                ("registry/app", "1.2", ""),
            ],
            [value[:3] for value in values],
        )
        hashes = [value[3] for value in values]
        self.assertEqual("unaffected", hashes[5])
        # The same hash as the next import calculates
        self.assertEqual([self._create_observation("registry:5000/app:1.3").identity_hash] * 2, hashes[:2])
        self.assertEqual([self._create_observation("app:1.3").identity_hash] * 3, hashes[2:5])
        self.assertEqual(modified, [value[4] for value in values])

        values = self._values()
        migration.adjust_docker_image_names(apps, None)
        self.assertEqual(values, self._values())

    def test_same_vulnerability_check(self) -> None:
        User.objects.create(username="superuser_docker", is_superuser=True)
        # Has the correct hash already
        correct_resolved = self._create_observation("registry:5000/app@sha256:a", parser_status=Status.STATUS_RESOLVED)
        older = self._create_wrong_observation("registry:5000/app:1.1")
        newest = self._create_wrong_observation("registry:5000/app:1.2")
        resolved = self._create_wrong_observation("registry:5000/app:1.3", parser_status=Status.STATUS_RESOLVED)
        other_file = self._create_wrong_observation("registry:5000/app:1.1", upload_filename="other")
        manual_parser = Parser.objects.create(
            name="manual_docker", type=Parser_Type.TYPE_MANUAL, source=Parser_Source.SOURCE_MANUAL
        )
        manual = [
            self._create_wrong_observation(f"registry:5000/app:{tag}", parser=manual_parser) for tag in ("1.1", "1.2")
        ]
        Observation_Log.objects.all().delete()

        # Fewer than the observations, so that the batching is used, a second run must not change anything
        for _ in range(2):
            with patch.object(migration, "BATCH_SIZE", 2):
                migration.adjust_docker_image_names(apps, None)

        identity_hash = correct_resolved.identity_hash
        for observation, status, expected_hash in (
            (correct_resolved, Status.STATUS_RESOLVED, ""),
            (older, Status.STATUS_RESOLVED, ""),
            (newest, Status.STATUS_OPEN, identity_hash),
            (resolved, Status.STATUS_RESOLVED, ""),
            (other_file, Status.STATUS_OPEN, identity_hash),
            (manual[0], Status.STATUS_OPEN, identity_hash),
            (manual[1], Status.STATUS_OPEN, identity_hash),
        ):
            observation.refresh_from_db()
            self.assertEqual(status, observation.parser_status)
            self.assertEqual(status, observation.current_status)
            self.assertEqual(expected_hash, observation.identity_hash)
            self.assertEqual("registry:5000/app", observation.origin_docker_image_name)

        log = Observation_Log.objects.get()
        self.assertEqual(older, log.observation)
        self.assertEqual(Status.STATUS_RESOLVED, log.status)
        self.assertEqual(Observation_Log_Comment.COMMENT_NOT_FOUND_IN_LATEST_SCAN, log.comment)

    def test_migration_is_not_atomic(self) -> None:
        # One transaction per product, so that the row locks are released in between
        self.assertFalse(migration.Migration.atomic)
