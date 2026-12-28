from itertools import batched

from django.db import migrations
from django.db.models import Q

from application.core.services.observation import (
    _normalize_origin_docker,
    get_identity_hash,
)

BATCH_SIZE = 1000


def adjust_docker_image_names(apps, schema_editor):
    # Names with a registry port or a digest have been split wrongly, the name is part of the identity_hash.
    # Of observations that have the same identity_hash afterwards, the import updates the newest unresolved one.
    Observation = apps.get_model("core", "Observation")
    observation_ids = list(
        Observation.objects.filter(
            Q(origin_docker_image_name__contains=":")
            | Q(origin_docker_image_name__contains="@")
            | Q(origin_docker_image_tag__contains="/")
        )
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    for batch_ids in batched(observation_ids, BATCH_SIZE):
        observations = list(
            Observation.objects.filter(pk__in=batch_ids)
            .select_related("origin_service")
            .defer("description", "recommendation", "origin_component_dependencies")
        )
        for observation in observations:
            _normalize_origin_docker(observation)
            observation.identity_hash = get_identity_hash(observation)
        Observation.objects.bulk_update(
            observations,
            [
                "origin_docker_image_name",
                "origin_docker_image_tag",
                "origin_docker_image_digest",
                "identity_hash",
            ],
        )


class Migration(migrations.Migration):
    # One transaction per batch, so that the row locks are released in between
    atomic = False

    dependencies = [
        ("core", "0109_alter_branch_cpe23_alter_branch_purl_and_more"),
    ]

    operations = [
        migrations.RunPython(
            adjust_docker_image_names,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
