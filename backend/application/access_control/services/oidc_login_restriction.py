import os

from application.commons.models import Settings

OIDC_LOGIN_RESTRICTION_GROUPS_ENV = "OIDC_LOGIN_RESTRICTION_GROUPS"


def get_effective_login_restriction_groups(settings: Settings) -> set[str]:
    """
    Return the effective set of groups allowed to log in via OIDC.

    The environment variable OIDC_LOGIN_RESTRICTION_GROUPS (comma-separated)
    takes precedence over Settings.oidc_login_restriction_groups. An empty
    result means the login restriction feature is off.
    """
    configured_groups = os.environ.get(OIDC_LOGIN_RESTRICTION_GROUPS_ENV, "") or settings.oidc_login_restriction_groups
    return {group.strip().lower() for group in configured_groups.split(",") if group.strip()}


def oidc_login_allowed(token_groups: list[str], settings: Settings) -> bool:
    """
    Check whether the groups of an OIDC token are allowed to log in.

    Allowed when the effective restriction set is empty (feature off),
    otherwise at least one token group must be in the restriction set.
    """
    restriction_groups = get_effective_login_restriction_groups(settings)
    if not restriction_groups:
        return True

    # Claim values are compared like the configured groups, trimmed and case-insensitive
    return bool(restriction_groups.intersection(str(group).strip().lower() for group in token_groups or []))
