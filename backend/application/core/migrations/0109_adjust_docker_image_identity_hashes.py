from django.db import migrations
from django.db.models import Q

from application.core.services.observation import (
    _normalize_origin_docker,
    get_identity_hash,
)

BATCH_SIZE = 1000


def adjust_docker_image_identity_hashes(apps, schema_editor):
    # Image names with a registry port or a digest were split wrongly, and the name is part of the identity_hash
    Observation = apps.get_model("core", "Observation")
    observations = (
        Observation.objects.filter(
            Q(origin_docker_image_name__contains=":")
            | Q(origin_docker_image_name__contains="@")
            | Q(origin_docker_image_tag__contains="/")
        )
        .select_related("origin_service")
        .order_by("id")
    )

    last_id = 0

    while True:
        batch = list(observations.filter(id__gt=last_id)[:BATCH_SIZE])
        if not batch:
            break

        for observation in batch:
            # The tag can be wrong, e.g. "5000/app", and is only overwritten if the image has one
            observation.origin_docker_image_tag = ""
            _normalize_origin_docker(observation)
            observation.identity_hash = get_identity_hash(observation)

        Observation.objects.bulk_update(
            batch,
            [
                "origin_docker_image_name",
                "origin_docker_image_tag",
                "origin_docker_image_digest",
                "identity_hash",
            ],
        )
        last_id = batch[-1].id


class Migration(migrations.Migration):
    # One transaction per batch, so that writes of an installation that is still running cannot deadlock with it
    atomic = False

    dependencies = [
        ("core", "0108_encrypt_empty_issue_tracker_api_key"),
    ]

    operations = [
        migrations.RunPython(
            adjust_docker_image_identity_hashes,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
