from pathlib import Path
from typing import Optional

import requests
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


def read_offline_or_download(filename: str, url: str) -> bytes:
    """Content of the file in OFFLINE_DATA_DIR if a directory is configured, otherwise downloaded from the URL"""
    path = get_offline_data_path(filename)
    if path:
        return path.read_bytes()

    response = requests.get(url, timeout=60)
    response.raise_for_status()
    return response.content
