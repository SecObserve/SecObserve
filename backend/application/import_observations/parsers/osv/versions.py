import re
from typing import Any, Optional

DEB_VERSION = re.compile(r"(?:(\d+):)?(\d[A-Za-z0-9.+~:-]*?)(?:-([A-Za-z0-9.+~]+))?")

APK_SUFFIXES = {"alpha": -4, "beta": -3, "pre": -2, "rc": -1, "cvs": 1, "svn": 2, "git": 3, "hg": 4, "p": 5}
APK_SUFFIX = re.compile(rf"_?({'|'.join(APK_SUFFIXES)})(\d*)")
APK_VERSION = re.compile(rf"(\d+)((?:\.\d+)*)([a-z]?)((?:_?(?:{'|'.join(APK_SUFFIXES)})\d*)*)(?:-r(\d+))?")


def parse_deb_version(version: Optional[str]) -> Optional[tuple[Any, ...]]:
    """See https://www.debian.org/doc/debian-policy/ch-controlfields.html#version"""
    match = DEB_VERSION.fullmatch(version or "")
    if not match:
        return None

    epoch, upstream, revision = match.groups()
    return int(epoch or 0), _get_deb_sort_key(upstream), _get_deb_sort_key(revision or "0")


def _get_deb_sort_key(part: str) -> list[tuple[list[int], int]]:
    # The 0 marks the end of the non-digits, only the tilde sorts before it
    return [
        ([_get_deb_character_order(character) for character in non_digits] + [0], int(digits or 0))
        for non_digits, digits in re.findall(r"(\D*)(\d*)", part)
    ]


def _get_deb_character_order(character: str) -> int:
    if character == "~":
        return -1
    # Letters sort before all other characters
    return ord(character) if character.isalpha() else ord(character) + 256


def parse_apk_version(version: Optional[str]) -> Optional[tuple[Any, ...]]:
    """See https://wiki.alpinelinux.org/wiki/Package_policies and `apk version --test`"""
    match = APK_VERSION.fullmatch(version or "")
    if not match:
        return None

    first_number, other_numbers, letter, suffixes, revision = match.groups()
    return (
        int(first_number),
        # Numbers with a leading zero are compared as text and sort before the others
        [(0, number) if number.startswith("0") else (1, int(number)) for number in other_numbers.split(".")[1:]],
        letter,
        # The last entry marks the end, "_rc" sorts before it and "_p" after it
        [(APK_SUFFIXES[suffix], int(number or 0)) for suffix, number in APK_SUFFIX.findall(suffixes)] + [(0, 0)],
        int(revision or 0),
    )
