from importlib import import_module
from unittest.mock import patch

from django.apps import apps
from django.test import TestCase
from django.utils import timezone

from application.core.models import Observation, Product, Service
from application.core.services.observation import get_identity_hash
from application.import_observations.models import Parser
from application.import_observations.types import Parser_Source, Parser_Type

migration = import_module("application.core.migrations.0109_adjust_docker_image_identity_hashes")


class TestAdjustDockerImageIdentityHashes(TestCase):
    def setUp(self) -> None:
        self.product = Product.objects.create(name="product")
        self.service = Service.objects.create(name="service", product=self.product)
        self.parser = Parser.objects.create(name="parser", type=Parser_Type.TYPE_SCA, source=Parser_Source.SOURCE_FILE)

    def _create_observation(self, name_tag: str, old_name: str, old_tag: str) -> Observation:
        observation = Observation.objects.create(
            title="title",
            product=self.product,
            parser=self.parser,
            origin_service=self.service,
            origin_docker_image_name_tag=name_tag,
            import_last_seen=timezone.now(),
        )
        # Values as they were stored before the fix
        Observation.objects.filter(pk=observation.pk).update(
            origin_docker_image_name=old_name,
            origin_docker_image_tag=old_tag,
            origin_docker_image_digest="",
            identity_hash="old",
        )
        return observation

    def test_adjust_docker_image_identity_hashes(self) -> None:
        cases = [
            # name_tag, old name, old tag, name, tag, digest
            ("reg:5000/app:1.2", "reg:5000/app:1.2", "", "reg:5000/app", "1.2", ""),
            ("reg:5000/app", "reg", "5000/app", "reg:5000/app", "", ""),
            ("app:1.2@sha256:abc", "app:1.2@sha256:abc", "", "app", "1.2", "sha256:abc"),
            ("app@sha256:abc", "app@sha256", "abc", "app", "", "sha256:abc"),
        ]
        observations = [self._create_observation(*case[:3]) for case in cases]
        unaffected = self._create_observation("example.com/app:1.2", "example.com/app", "1.2")

        # More observations than the batch size, so that the batching is used
        with patch.object(migration, "BATCH_SIZE", 2):
            migration.adjust_docker_image_identity_hashes(apps, None)

        for case, observation in zip(cases, observations):
            with self.subTest(case[0]):
                modified = observation.modified
                observation.refresh_from_db()
                self.assertEqual(case[0], observation.origin_docker_image_name_tag)
                self.assertEqual(
                    case[3:],
                    (
                        observation.origin_docker_image_name,
                        observation.origin_docker_image_tag,
                        observation.origin_docker_image_digest,
                    ),
                )
                self.assertEqual(get_identity_hash(observation), observation.identity_hash)
                self.assertEqual(modified, observation.modified)

        unaffected.refresh_from_db()
        self.assertEqual("old", unaffected.identity_hash)

    def test_migration_is_not_atomic(self) -> None:
        # One transaction per batch is what keeps the migration from deadlocking with a running installation
        self.assertFalse(migration.Migration.atomic)
