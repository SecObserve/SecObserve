import gzip
import math
import re
from collections.abc import Iterator, Sequence
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Optional, Union

import requests
from django.db import transaction
from urllib3 import HTTPResponse

from application.commons.services.offline_data import get_offline_data_path
from application.core.models import Observation
from application.core.types import Status
from application.epss.models import EPSS_Score, EPSS_Status
from application.epss.queries.epss_score import get_epss_scores_by_cves

BATCH_SIZE = 1000

# Fields read and written by apply_epss()
EPSS_FIELDS = ("vulnerability_id", "epss_score", "epss_percentile")


def batched_cve_observations(fields: Sequence[str], batch_size: int = BATCH_SIZE) -> Iterator[list[Observation]]:
    """Unresolved observations with a CVE, in batches.

    Keyset pagination instead of a paginator: with hundreds of thousands of observations, the
    growing OFFSET of a paginator makes the last pages far more expensive than the first ones.

    Only the given fields are loaded, because the large text and JSON fields of hundreds of
    thousands of observations need gigabytes of memory. Accessing any other field of the
    returned observations costs one query per observation.
    """
    observations = (
        Observation.objects.filter(vulnerability_id__startswith="CVE-")
        .exclude(current_status=Status.STATUS_RESOLVED)
        .only(*fields)
        .order_by("id")
    )

    last_id = 0
    while True:
        batch = list(observations.filter(id__gt=last_id)[:batch_size])
        if not batch:
            return
        yield batch
        last_id = batch[-1].pk


def import_epss() -> str:
    source: Optional[Union[Path, HTTPResponse]] = get_offline_data_path("epss_scores-current.csv.gz")
    if not source:
        response = requests.get(
            "https://epss.cyentia.com/epss_scores-current.csv.gz",
            timeout=60,
            stream=True,
        )
        response.raise_for_status()
        # Like response.content, undo a Content-Encoding of the HTTP response
        response.raw.decode_content = True
        source = response.raw

    counter = 0
    scores = []
    num_epss_scores = 0
    # A broken or truncated file must not leave the scores deleted or only partly imported
    with transaction.atomic(), gzip.open(source, "rt") as lines:
        # Decompressed while it is downloaded, to not hold the whole file in memory
        EPSS_Score.objects.all().delete()

        for line in lines:
            decoded_line = line.rstrip("\r\n")

            if decoded_line.startswith("#"):
                epss_date = re.search(r"(\d{4}-\d{2}-\d{2})", decoded_line)
                if epss_date:
                    epss_status = EPSS_Status.load()
                    epss_status.score_date = datetime.strptime(epss_date.group(0), "%Y-%m-%d")
                    epss_status.save()

            if decoded_line.startswith("CVE"):
                elements = decoded_line.split(",")
                if len(elements) == 3:
                    scores.append(
                        EPSS_Score(
                            cve=elements[0],
                            epss_score=elements[1],
                            epss_percentile=elements[2],
                        )
                    )
                    num_epss_scores += 1
                    counter += 1
                if counter == 1000:
                    EPSS_Score.objects.bulk_create(scores)
                    counter = 0
                    scores = []
        if scores:
            EPSS_Score.objects.bulk_create(scores)

    return f"Imported {num_epss_scores} EPSS scores."


def epss_apply_observations(step: Decimal) -> tuple[int, list[int]]:
    """Number of observations with changed EPSS data and the pks of those whose score or percentile crossed a step."""
    num_observations = 0
    crossed: list[int] = []

    for observations in batched_cve_observations(EPSS_FIELDS):
        epss_scores = get_epss_scores_by_cves(observation.vulnerability_id for observation in observations)
        updates = []
        for observation in observations:
            before = (observation.epss_score, observation.epss_percentile)
            if apply_epss(observation, epss_scores):
                updates.append(observation)
                if epss_step_crossed(before[0], observation.epss_score, step) or epss_step_crossed(
                    before[1], observation.epss_percentile, step
                ):
                    crossed.append(observation.pk)

        Observation.objects.bulk_update(updates, ["epss_score", "epss_percentile"])
        num_observations += len(updates)

    return num_observations, crossed


def epss_step_crossed(before: Optional[Decimal], after: Optional[Decimal], step: Decimal) -> bool:
    """True when the value moved into another multiple of the step, or appeared or disappeared."""
    return _step(before, step) != _step(after, step)


def _step(value: Optional[Decimal], step: Decimal) -> Optional[int]:
    return None if value is None else math.floor(Decimal(value) / step)


def apply_epss(observation: Observation, epss_scores: Optional[dict[str, EPSS_Score]] = None) -> bool:
    if observation.vulnerability_id.startswith("CVE-"):
        if epss_scores is None:
            try:
                epss_score: Optional[EPSS_Score] = EPSS_Score.objects.get(cve=observation.vulnerability_id)
            except EPSS_Score.DoesNotExist:
                return False
        else:
            epss_score = epss_scores.get(observation.vulnerability_id)
        if not epss_score:
            return False

        new_epss_score = round(epss_score.epss_score * 100, 3) if epss_score.epss_score else None
        new_epss_percentile = round(epss_score.epss_percentile * 100, 3) if epss_score.epss_percentile else None
        if observation.epss_score != new_epss_score or observation.epss_percentile != new_epss_percentile:
            observation.epss_score = new_epss_score
            observation.epss_percentile = new_epss_percentile
            return True

    return False
