import re

from django import template
from django.utils.html import conditional_escape
from django.utils.safestring import SafeString, mark_safe

register = template.Library()

QUOTED = re.compile(r"&quot;(.+?)&quot;")


@register.filter
def slack_escape(value: object) -> str:
    # Slack reads <...> as links and mentions like <!channel>, values from scanners must not create them
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


@register.filter
def bold_quoted(value: str) -> SafeString:
    # Escaped before marking safe, so the <strong> tags are the only markup in the result
    return mark_safe(QUOTED.sub(r"<strong>&quot;\1&quot;</strong>", conditional_escape(value)))  # nosec B308
