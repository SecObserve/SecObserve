from pathlib import Path
from typing import Optional

from django.conf import settings


def get_offline_data_path(filename: str) -> Optional[Path]:
    """Path of a data file in OFFLINE_DATA_DIR, None if no directory is configured"""
    if not settings.OFFLINE_DATA_DIR:
        return None

    directory = Path(settings.OFFLINE_DATA_DIR).resolve()
    path = (directory / filename).resolve()
    # The file names of the ScanCode LicenseDB details come from index.json
    if not path.is_relative_to(directory):
        raise ValueError(f"{filename} is outside of OFFLINE_DATA_DIR")
    return path
