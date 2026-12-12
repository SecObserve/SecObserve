import json
from datetime import UTC, datetime
from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string
from django.test import override_settings

from unittests.base_test_case import BaseTestCase

# Representative contexts for every notification template, mirroring the kwargs the
# senders in application/notifications/services actually pass. Templates whose callers
# pass object graphs (observation, rule, product, user) get simple stand-ins exposing
# exactly the attributes each template renders.


class _Obj:
    """Attribute bag standing in for model instances in template contexts."""

    def __init__(self, **attrs):
        self.__dict__.update(attrs)


def _observation_context() -> dict:
    return dict(
        first_line='Observation "Some observation" changed',
        first_name=" Jane",
        observation=_Obj(
            product=_Obj(name="Test product"),
            branch=_Obj(name="main"),
            origin_service=_Obj(name="Service A"),
            title="Some observation",
            description="The package parses untrusted input without a length limit. " * 8,
            vulnerability_id="CVE-2024-1234",
            origin_component_name_version="component:1.0.0",
            current_severity="High",
            cvss4_score="8.1",
            cvss3_score="7.5",
            epss_score="0.42",
            current_status="Open",
            current_priority=3,
            scanner="Trivy",
            created=datetime(2026, 11, 20, 2, 15, tzinfo=UTC),
            last_observation_log=datetime(2026, 12, 3, 8, 40, tzinfo=UTC),
        ),
        observation_url="https://secobserve.example.com/#/observations/1/show",
    )


def _observation_title_context() -> dict:
    context = _observation_context()
    context["url"] = "https://secobserve.example.com/#/observations?filter={}"
    return context


def _assessment_approval_context() -> dict:
    return dict(
        first_line='Assessment for observation "Some observation" has been approved',
        first_name=" Jane",
        observation=_Obj(
            product=_Obj(name="Test product"),
            branch=_Obj(name="main"),
            origin_service=_Obj(name="Service A"),
            title="Some observation",
        ),
        observation_log=_Obj(
            severity="High",
            status="In review",
            priority_changed=True,
            priority=2,
            vex_justification="component_notAffected",
            comment="Some comment",
            user=_Obj(full_name="Jane Doe"),
            created=datetime(2026, 12, 3, 8, 40, tzinfo=UTC),
        ),
        observation_log_url="https://secobserve.example.com/#/observation_logs/1/show",
    )


def _product_rule_context() -> dict:
    return dict(
        first_line='Product rule "Some rule" needs approval',
        first_name=" Jane",
        rule=_Obj(
            product=_Obj(name="Test product"),
            name="Some rule",
            type="Status",
            new_severity="Medium",
            new_status="In review",
            description="Findings of the test fixtures go to review first.",
            user=_Obj(full_name="Jane Doe"),
        ),
        rule_url="https://secobserve.example.com/#/product_rules/1/show",
    )


def _product_security_gate_context() -> dict:
    return dict(
        first_line="The security gate of product Test product changed to Failed",
        first_name=" Jane",
        product=_Obj(name="Test product"),
        product_url="https://secobserve.example.com/#/products/1/show",
        security_gate_status="Failed",
    )


def _exception_context() -> dict:
    return dict(
        first_name=" Jane",
        exception_class="Exception",
        exception_message="Something went wrong",
        exception_trace="Traceback ...",
        date_time=datetime(2026, 12, 3, 8, 40, 12, tzinfo=UTC),
    )


def _task_exception_context() -> dict:
    context = _exception_context()
    context.update(function="some_function", arguments="()", user=_Obj(full_name="Jane Doe"))
    return context


def _product_member_context() -> dict:
    return dict(
        first_name=" Jane",
        role_name="Writer",
        product_kind="product",
        product_name="Test product",
        added_by="John Doe",
        url="https://secobserve.example.com/#/products/1/show",
    )


def _product_invitation_context() -> dict:
    return dict(
        role_name="Writer",
        product_kind="product",
        product_name="Test product",
        invited_by="John Doe",
        url="https://secobserve.example.com/#/products/1/show",
        expires_at=datetime(2026, 12, 10, 8, 40, tzinfo=UTC),
        oidc_enabled=True,
    )


# Templates are stored per channel (email/, slack/, msteams/, msteams_v2/), the file name is the notification type
CONTEXTS = {
    "observation": _observation_context,
    "observation_title": _observation_title_context,
    "assessment_approval": _assessment_approval_context,
    "product_rule": _product_rule_context,
    "product_security_gate": _product_security_gate_context,
    "exception": _exception_context,
    "task_exception": _task_exception_context,
    "product_member": _product_member_context,
    "product_invitation": _product_invitation_context,
}


class TemplateAuditTestCase(BaseTestCase):
    """Every notification template must render without errors and without leftover
    placeholders. The contexts mirror the kwargs the sending services pass, so a
    template referencing a variable no sender provides is caught here."""

    def test_all_templates_render_without_leftover_placeholders(self):
        # .../backend/unittests/notifications/services/this_file.py -> parents[3] is backend/
        templates_dir = Path(__file__).resolve().parents[3] / "application" / "notifications" / "templates"
        template_files = sorted(path for path in templates_dir.rglob("*.tpl") if "test" not in path.name)
        self.assertGreater(len(template_files), 20)

        # A variable missing from the context renders as a leftover placeholder instead of an empty string
        templates = [{**settings.TEMPLATES[0], "OPTIONS": {**settings.TEMPLATES[0]["OPTIONS"]}}]
        templates[0]["OPTIONS"]["string_if_invalid"] = "{{ missing: %s }}"

        problems = []
        for path in template_files:
            relative_path = str(path.relative_to(templates_dir))
            if path.stem.startswith("_"):
                # Partials like email_html/_row.tpl are rendered as part of every HTML email
                continue
            if path.stem not in CONTEXTS:
                problems.append(f"{relative_path}: no context in CONTEXTS")
                continue
            try:
                with override_settings(TEMPLATES=templates):
                    rendered = render_to_string(relative_path, CONTEXTS[path.stem]())
            except Exception as exception:  # pylint: disable=broad-exception-caught
                problems.append(f"{relative_path}: rendering failed: {exception}")
                continue
            if "{{" in rendered or "{%" in rendered:
                # {% left in the output of an invoice-like template would be a bug too,
                # but raw template tags in rendered text are always suspicious
                problems.append(f"{relative_path}: leftover template tags in rendered output")
            if rendered.strip() == "":
                problems.append(f"{relative_path}: rendered to an empty string")

        self.assertEqual([], problems)

    def test_html_email_escapes_values_from_scanners(self):
        context = _observation_context()
        context["observation"].title = "<script>alert(1)</script>"
        context["observation"].description = '<img src="x" onerror="alert(2)">'

        rendered = render_to_string("email_html/observation.tpl", context)

        self.assertNotIn("<script>", rendered)
        self.assertNotIn("<img", rendered)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)

    def test_slack_exception_trace_is_fenced_once(self):
        # The Slack senders pass the trace already wrapped in a code block, see _get_stack_trace
        for template in ("slack/exception.tpl", "slack/task_exception.tpl"):
            context = _task_exception_context()
            context["exception_trace"] = "```\nTraceback ...\n```"
            self.assertEqual(2, json.loads(render_to_string(template, context))["text"].count("```"), template)

            context["exception_trace"] = ""
            self.assertNotIn("```", json.loads(render_to_string(template, context))["text"], template)
