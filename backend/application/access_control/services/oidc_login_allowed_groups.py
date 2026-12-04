import os

from rest_framework.exceptions import PermissionDenied

OIDC_LOGIN_ALLOWED_GROUPS_ENV = "OIDC_LOGIN_ALLOWED_GROUPS"


class OIDCLoginNotAllowed(PermissionDenied):
    # 403 with a code instead of 401, the frontend would treat a 401 as an expired session and sign in again
    default_detail = "You are not allowed to log in to this instance"
    default_code = "oidc_login_not_allowed"


def get_oidc_login_allowed_groups() -> set[str]:
    """
    Return the set of groups allowed to log in via OIDC, from the comma-separated
    environment variable OIDC_LOGIN_ALLOWED_GROUPS. An empty result means
    every OIDC user may log in.
    """
    configured_groups = os.environ.get(OIDC_LOGIN_ALLOWED_GROUPS_ENV, "")
    return {group.strip().lower() for group in configured_groups.split(",") if group.strip()}


def oidc_login_allowed(token_groups: list[str]) -> bool:
    """
    Check whether the groups of an OIDC token are allowed to log in.

    Allowed when no allowed groups are configured,
    otherwise at least one token group must be one of the allowed groups.
    """
    allowed_groups = get_oidc_login_allowed_groups()
    if not allowed_groups:
        return True

    # Claim values are compared like the configured groups, trimmed and case-insensitive
    return bool(allowed_groups.intersection(str(group).strip().lower() for group in token_groups or []))
