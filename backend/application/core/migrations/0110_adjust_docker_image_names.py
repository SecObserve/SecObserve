from django.db import migrations, transaction
from django.db.models import Q
from django.utils import timezone

from application.core.services.observation import (
    _normalize_origin_docker,
    get_identity_hash,
)
from application.core.types import (
    Assessment_Status,
    Observation_Log_Comment,
    Status,
)

BATCH_SIZE = 1000


def adjust_docker_image_names(apps, schema_editor):
    # Names with a registry port or a digest have been split wrongly, the name is part of the identity_hash
    Observation = apps.get_model("core", "Observation")
    product_ids = (
        Observation.objects.filter(
            Q(origin_docker_image_name__contains=":")
            | Q(origin_docker_image_name__contains="@")
            | Q(origin_docker_image_tag__contains="/")
        )
        .order_by("product_id")
        .values_list("product_id", flat=True)
        .distinct()
    )
    for product_id in list(product_ids):
        with transaction.atomic():
            _adjust_product(apps, product_id)


def _adjust_product(apps, product_id):
    Observation = apps.get_model("core", "Observation")
    observations = (
        Observation.objects.filter(product_id=product_id)
        .exclude(origin_docker_image_name="")
        .select_related("origin_service", "parser")
        .defer("description", "recommendation", "origin_component_dependencies")
    )

    # Observations the import cannot tell apart, because they have the same hash in the same vulnerability check
    groups = {}
    adjusted_keys = set()
    for observation in observations:
        before = (observation.origin_docker_image_name, observation.origin_docker_image_tag)
        _normalize_origin_docker(observation)
        adjusted = before != (observation.origin_docker_image_name, observation.origin_docker_image_tag)
        if adjusted:
            observation.identity_hash = get_identity_hash(observation)

        key = _get_key(observation)
        groups.setdefault(key, []).append(observation)
        if adjusted:
            adjusted_keys.add(key)

    updates = []
    resolved = []
    for key in adjusted_keys:
        # The newest unresolved observation keeps the hash and is updated by the next import
        *others, _ = sorted(groups[key], key=lambda o: (o.parser_status != Status.STATUS_RESOLVED, o.pk))
        for observation in others:
            observation.identity_hash = ""
            if observation.parser_status != Status.STATUS_RESOLVED:
                resolved.append(observation)
        updates.extend(groups[key])

    _resolve(apps, product_id, resolved)

    Observation.objects.bulk_update(
        updates,
        [
            "origin_docker_image_name",
            "origin_docker_image_tag",
            "origin_docker_image_digest",
            "identity_hash",
            "parser_status",
            "current_status",
            "last_observation_log",
            "modified",
        ],
        batch_size=BATCH_SIZE,
    )


def _get_key(observation):
    if observation.parser.type == "Manual":
        # Never changed by an import
        return observation.pk

    # Same as the import, which looks at the parser only without a file and an API configuration
    is_file_or_api = observation.upload_filename or observation.api_configuration_name
    return (
        observation.branch_id,
        observation.origin_service_id,
        observation.upload_filename,
        observation.api_configuration_name,
        None if is_file_or_api else observation.parser_id,
        observation.identity_hash,
    )


def _resolve(apps, product_id, observations):
    # Done here and not by the next import, saving them there would set their hash again
    if not observations:
        return

    Observation_Log = apps.get_model("core", "Observation_Log")
    Product = apps.get_model("core", "Product")
    User = apps.get_model("access_control", "User")

    user = User.objects.filter(is_superuser=True).order_by("pk").first()
    now = timezone.now()
    logs = []
    for observation in observations:
        if user and observation.current_status != Status.STATUS_RESOLVED:
            logs.append(
                Observation_Log(
                    observation=observation,
                    user=user,
                    status=Status.STATUS_RESOLVED,
                    comment=Observation_Log_Comment.COMMENT_NOT_FOUND_IN_LATEST_SCAN,
                    assessment_status=Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED,
                    vex_statement_id=observation.vex_statement_id,
                )
            )
            observation.last_observation_log = now
        observation.parser_status = Status.STATUS_RESOLVED
        observation.current_status = Status.STATUS_RESOLVED
        observation.modified = now

    Observation_Log.objects.bulk_create(logs, batch_size=BATCH_SIZE)
    Product.objects.filter(pk=product_id).update(last_observation_change=now)


class Migration(migrations.Migration):
    # One transaction per product, so that the row locks are released in between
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
