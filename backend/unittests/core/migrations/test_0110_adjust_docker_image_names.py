from importlib import import_module
from unittest.mock import patch

from django.apps import apps
from django.test import TestCase
from django.utils import timezone

from application.core.models import Observation, Product, Service
from application.core.types import Status
from application.import_observations.models import Parser
from application.import_observations.types import Parser_Source, Parser_Type

migration = import_module("application.core.migrations.0110_adjust_docker_image_names")

FIELDS = ("origin_docker_image_name", "origin_docker_image_tag", "origin_docker_image_digest", "identity_hash")


class TestAdjustDockerImageNames(TestCase):
    def setUp(self) -> None:
        self.product = Product.objects.create(name="product")
        self.service = Service.objects.create(product=self.product, name="service")
        self.parser = Parser.objects.create(name="parser", type=Parser_Type.TYPE_SCA, source=Parser_Source.SOURCE_FILE)

    def _create_observation(self, name_tag: str) -> Observation:
        return Observation.objects.create(
            title="observation",
            product=self.product,
            parser=self.parser,
            parser_status=Status.STATUS_OPEN,
            import_last_seen=timezone.now(),
            origin_service=self.service,
            origin_docker_image_name_tag=name_tag,
        )

    def _values(self) -> list[tuple]:
        return list(Observation.objects.order_by("id").values_list(*FIELDS, "modified"))

    def test_adjust_docker_image_names(self) -> None:
        # Name and tag as they have been stored before
        for name_tag, old_name, old_tag in (
            ("registry:5000/app:1.2", "registry:5000/app:1.2", ""),
            ("registry:5000/app", "registry", "5000/app"),
            ("app:1.2@sha256:abc", "app:1.2@sha256:abc", ""),
            ("app@sha256:abc", "app@sha256", "abc"),
            ("app:sha256:abc", "app:sha256:abc", ""),
        ):
            observation = self._create_observation(name_tag)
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

        # Fewer than the observations, so that there are several batches
        with patch.object(migration, "BATCH_SIZE", 2):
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

    def test_migration_is_not_atomic(self) -> None:
        # One transaction per batch, so that the row locks are released in between
        self.assertFalse(migration.Migration.atomic)
