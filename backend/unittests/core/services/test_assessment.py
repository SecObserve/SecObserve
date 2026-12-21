from datetime import date, timedelta
from typing import Optional
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from application.access_control.models import (
    Authorization_Group,
    Authorization_Group_Member,
    User,
)
from application.audit_trail.models import Product_Audit_Event
from application.authorization.services.roles_permissions import Roles
from application.core.models import (
    Observation,
    Observation_Log,
    Product,
    Product_Authorization_Group_Member,
    Product_Member,
)
from application.core.services.assessment import (
    assessment_approval,
    remove_assessment,
    save_assessment,
)
from application.core.services.assessment_approver import (
    assessment_approvers_configured,
    get_effective_assessment_approvers,
    is_user_designated_assessment_approver,
    user_is_allowed_assessment_approver,
)
from application.core.services.observations_bulk_actions import (
    observation_logs_bulk_approval,
)
from application.core.types import (
    Assessment_Status,
    Observation_Log_Comment,
    Severity,
    Status,
    VEX_Justification,
)
from application.notifications.types import Webhook_Event_Type
from unittests.base_test_case import BaseTestCase


class TestAssessmentApproverResolution(TestCase):
    """Unit tests for the designated-approver resolution and membership check."""

    def setUp(self) -> None:
        self.approver = User.objects.create(username="approver@example.com")
        self.other = User.objects.create(username="other@example.com")
        self.group_user = User.objects.create(username="group_user@example.com")

        self.group = Authorization_Group.objects.create(name="security_team")
        Authorization_Group_Member.objects.create(authorization_group=self.group, user=self.group_user)

        self.product_group = Product.objects.create(name="pg", is_product_group=True)
        self.product = Product.objects.create(name="p", product_group=self.product_group)
        Product_Member.objects.create(product=self.product, user=self.approver, role=Roles.Writer)
        Product_Member.objects.create(product=self.product, user=self.other, role=Roles.Writer)
        Product_Authorization_Group_Member.objects.create(
            product=self.product, authorization_group=self.group, role=Roles.Writer
        )
        Product_Authorization_Group_Member.objects.create(
            product=self.product_group, authorization_group=self.group, role=Roles.Writer
        )

    def test_no_approvers_configured_allows_anyone(self) -> None:
        self.assertTrue(user_is_allowed_assessment_approver(self.product, self.other))

    def test_direct_approver_user(self) -> None:
        self.product.assessment_approvers.add(self.approver)
        self.assertTrue(user_is_allowed_assessment_approver(self.product, self.approver))
        self.assertFalse(user_is_allowed_assessment_approver(self.product, self.other))

    def test_approver_via_authorization_group(self) -> None:
        self.product.assessment_approver_authorization_groups.add(self.group)
        self.assertTrue(user_is_allowed_assessment_approver(self.product, self.group_user))
        self.assertFalse(user_is_allowed_assessment_approver(self.product, self.other))

    def test_inheritance_is_union_of_product_and_group(self) -> None:
        self.product_group.assessment_approvers.add(self.approver)
        self.product.assessment_approvers.add(self.other)

        user_ids, group_ids = get_effective_assessment_approvers(self.product)
        self.assertEqual(user_ids, {self.approver.pk, self.other.pk})
        self.assertEqual(group_ids, set())

        # approver inherited from the product group, other configured on the product
        self.assertTrue(user_is_allowed_assessment_approver(self.product, self.approver))
        self.assertTrue(user_is_allowed_assessment_approver(self.product, self.other))

    def test_inherited_group_membership(self) -> None:
        self.product_group.assessment_approver_authorization_groups.add(self.group)
        self.assertTrue(user_is_allowed_assessment_approver(self.product, self.group_user))
        self.assertFalse(user_is_allowed_assessment_approver(self.product, self.other))

    def test_reader_authorization_group_does_not_count_as_designated_approver(self) -> None:
        reader_group = Authorization_Group.objects.create(name="reader_team")
        Authorization_Group_Member.objects.create(authorization_group=reader_group, user=self.group_user)
        Product_Authorization_Group_Member.objects.create(
            product=self.product, authorization_group=reader_group, role=Roles.Reader
        )
        self.product.assessment_approver_authorization_groups.add(reader_group)

        self.assertFalse(user_is_allowed_assessment_approver(self.product, self.group_user))

    def test_direct_writer_designated_user_is_not_blocked_by_reader_group_membership(self) -> None:
        reader_group = Authorization_Group.objects.create(name="reader_team_for_direct_writer")
        Authorization_Group_Member.objects.create(authorization_group=reader_group, user=self.approver)
        Product_Authorization_Group_Member.objects.create(
            product=self.product, authorization_group=reader_group, role=Roles.Reader
        )
        self.product.assessment_approvers.add(self.approver)

        self.assertTrue(is_user_designated_assessment_approver(self.product, self.approver))
        self.assertTrue(user_is_allowed_assessment_approver(self.product, self.approver))

    def test_reader_group_designation_does_not_allow_member_even_with_direct_writer_role(self) -> None:
        reader_group = Authorization_Group.objects.create(name="reader_team_for_writer")
        Authorization_Group_Member.objects.create(authorization_group=reader_group, user=self.approver)
        Product_Authorization_Group_Member.objects.create(
            product=self.product, authorization_group=reader_group, role=Roles.Reader
        )
        self.product.assessment_approver_authorization_groups.add(reader_group)

        self.assertFalse(is_user_designated_assessment_approver(self.product, self.approver))
        self.assertFalse(user_is_allowed_assessment_approver(self.product, self.approver))

    def test_inherited_writer_group_allows_member_with_direct_reader_role_on_product(self) -> None:
        inherited_group_user = User.objects.create(username="inherited_group_reader@example.com")
        inherited_group = Authorization_Group.objects.create(name="inherited_writer_team")
        Authorization_Group_Member.objects.create(authorization_group=inherited_group, user=inherited_group_user)
        Product_Member.objects.create(product=self.product, user=inherited_group_user, role=Roles.Reader)
        Product_Authorization_Group_Member.objects.create(
            product=self.product_group, authorization_group=inherited_group, role=Roles.Writer
        )
        self.product_group.assessment_approver_authorization_groups.add(inherited_group)

        self.assertTrue(is_user_designated_assessment_approver(self.product, inherited_group_user))
        self.assertTrue(user_is_allowed_assessment_approver(self.product, inherited_group_user))


class TestDesignatedAssessmentApprover(TestCase):
    """Strict designated-approver check used to grant the assessment permission."""

    def setUp(self) -> None:
        self.approver = User.objects.create(username="designated@example.com")
        self.other = User.objects.create(username="not_designated@example.com")
        self.group_user = User.objects.create(username="group_member@example.com")

        self.group = Authorization_Group.objects.create(name="approver_team")
        Authorization_Group_Member.objects.create(authorization_group=self.group, user=self.group_user)

        self.product_group = Product.objects.create(name="pg2", is_product_group=True)
        self.product = Product.objects.create(name="p2", product_group=self.product_group)
        Product_Authorization_Group_Member.objects.create(
            product=self.product, authorization_group=self.group, role=Roles.Writer
        )
        Product_Authorization_Group_Member.objects.create(
            product=self.product_group, authorization_group=self.group, role=Roles.Writer
        )

    def test_no_approvers_configured_denies_everyone(self) -> None:
        # Unlike user_is_allowed_assessment_approver, the strict check returns False when empty.
        self.assertFalse(is_user_designated_assessment_approver(self.product, self.other))

    def test_direct_designated_user(self) -> None:
        self.product.assessment_approvers.add(self.approver)
        self.assertTrue(is_user_designated_assessment_approver(self.product, self.approver))
        self.assertFalse(is_user_designated_assessment_approver(self.product, self.other))

    def test_designated_via_authorization_group(self) -> None:
        self.product.assessment_approver_authorization_groups.add(self.group)
        self.assertTrue(is_user_designated_assessment_approver(self.product, self.group_user))
        self.assertFalse(is_user_designated_assessment_approver(self.product, self.other))

    def test_designated_inherited_from_product_group(self) -> None:
        self.product_group.assessment_approvers.add(self.approver)
        self.assertTrue(is_user_designated_assessment_approver(self.product, self.approver))
        self.assertFalse(is_user_designated_assessment_approver(self.product, self.other))

    def test_approvers_configured_false_when_empty(self) -> None:
        self.assertFalse(assessment_approvers_configured(self.product))

    def test_approvers_configured_true_with_direct_user(self) -> None:
        self.product.assessment_approvers.add(self.approver)
        self.assertTrue(assessment_approvers_configured(self.product))

    def test_approvers_configured_true_with_group(self) -> None:
        self.product.assessment_approver_authorization_groups.add(self.group)
        self.assertTrue(assessment_approvers_configured(self.product))

    def test_approvers_configured_true_inherited_from_product_group(self) -> None:
        self.product_group.assessment_approvers.add(self.approver)
        self.assertTrue(assessment_approvers_configured(self.product))


class TestAssessmentApprovalEnforcement(BaseTestCase):
    """Enforcement of the designated-approver restriction in the approval services."""

    fixtures = ["unittests/fixtures/unittests_fixtures.json"]

    def setUp(self) -> None:
        super().setUp()
        # Observation log 1 belongs to observation 1 / product 1, authored by user 2.
        self.log = Observation_Log.objects.get(pk=1)
        self.log.assessment_status = Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL
        self.log.save()
        self.product = Product.objects.get(pk=1)
        self.author = User.objects.get(pk=2)
        self.outsider = User.objects.get(pk=3)
        self.approver = User.objects.create(username="assessment_writer@example.com")
        Product_Member.objects.create(product=self.product, user=self.approver, role=Roles.Writer)
        self.owner = User.objects.create(username="assessment_owner@example.com")
        Product_Member.objects.create(product=self.product, user=self.owner, role=Roles.Owner)

    @patch("application.core.services.assessment.get_current_user")
    def test_empty_configuration_allows_any_non_author(self, mock_user) -> None:
        mock_user.return_value = self.outsider
        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None)
        self.log.refresh_from_db()
        self.assertEqual(self.log.assessment_status, Assessment_Status.ASSESSMENT_STATUS_REJECTED)
        self.assertEqual(self.log.approval_user, self.outsider)

    @patch("application.core.services.assessment.get_current_user")
    def test_designated_approver_can_approve(self, mock_user) -> None:
        self.product.assessment_approvers.add(self.approver)
        mock_user.return_value = self.approver
        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None)
        self.log.refresh_from_db()
        self.assertEqual(self.log.approval_user, self.approver)

    @patch("application.core.services.assessment.get_current_user")
    def test_direct_writer_designated_user_with_reader_group_membership_can_approve(self, mock_user) -> None:
        reader_group = Authorization_Group.objects.create(name="reader_group_for_designated_writer")
        Authorization_Group_Member.objects.create(authorization_group=reader_group, user=self.approver)
        Product_Authorization_Group_Member.objects.create(
            product=self.product, authorization_group=reader_group, role=Roles.Reader
        )
        self.product.assessment_approvers.add(self.approver)
        mock_user.return_value = self.approver

        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None)

        self.log.refresh_from_db()
        self.assertEqual(self.log.approval_user, self.approver)

    @patch("application.core.services.assessment.get_current_user")
    def test_reader_group_designation_does_not_allow_direct_writer_member_to_approve(self, mock_user) -> None:
        reader_group = Authorization_Group.objects.create(name="reader_group_for_writer")
        Authorization_Group_Member.objects.create(authorization_group=reader_group, user=self.approver)
        Product_Authorization_Group_Member.objects.create(
            product=self.product, authorization_group=reader_group, role=Roles.Reader
        )
        self.product.assessment_approver_authorization_groups.add(reader_group)
        mock_user.return_value = self.approver

        with self.assertRaises(ValidationError):
            assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None)

        self.log.refresh_from_db()
        self.assertEqual(self.log.assessment_status, Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL)

    @patch("application.core.services.assessment.get_current_user")
    def test_inherited_writer_group_member_with_direct_reader_role_can_approve(self, mock_user) -> None:
        product_group = Product.objects.create(name="approval_product_group", is_product_group=True)
        self.product.product_group = product_group
        self.product.save()
        inherited_group_user = User.objects.create(username="approval_group_reader@example.com")
        inherited_group = Authorization_Group.objects.create(name="approval_writer_group")
        Authorization_Group_Member.objects.create(authorization_group=inherited_group, user=inherited_group_user)
        Product_Member.objects.create(product=self.product, user=inherited_group_user, role=Roles.Reader)
        Product_Authorization_Group_Member.objects.create(
            product=product_group, authorization_group=inherited_group, role=Roles.Writer
        )
        product_group.assessment_approver_authorization_groups.add(inherited_group)
        mock_user.return_value = inherited_group_user

        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None)

        self.log.refresh_from_db()
        self.assertEqual(self.log.approval_user, inherited_group_user)

    @patch("application.core.services.assessment.get_current_user")
    def test_non_approver_is_rejected_when_configured(self, mock_user) -> None:
        self.product.assessment_approvers.add(self.approver)
        mock_user.return_value = self.outsider
        with self.assertRaises(ValidationError):
            assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None)
        self.log.refresh_from_db()
        self.assertEqual(self.log.assessment_status, Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL)

    @patch("application.core.services.assessment.get_current_user")
    def test_owner_can_approve_other_users_assessments_when_not_designated(self, mock_user) -> None:
        self.product.assessment_approvers.add(self.approver)
        mock_user.return_value = self.owner
        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None)
        self.log.refresh_from_db()
        self.assertEqual(self.log.approval_user, self.owner)

    @patch("application.core.services.assessment.get_current_user")
    def test_owner_self_approval_blocked_when_not_designated(self, mock_user) -> None:
        self.product.assessment_approvers.add(self.approver)
        self.log.user = self.owner
        self.log.save()
        mock_user.return_value = self.owner
        with self.assertRaises(ValidationError):
            assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None)

    @patch("application.core.services.assessment.get_current_user")
    def test_owner_self_approval_blocked_even_if_designated(self, mock_user) -> None:
        self.product.assessment_approvers.add(self.owner)
        self.log.user = self.owner
        self.log.save()
        mock_user.return_value = self.owner
        with self.assertRaises(ValidationError):
            assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None)

    @patch("application.core.services.assessment.get_current_user")
    def test_non_owner_self_approval_blocked_even_if_designated_approver(self, mock_user) -> None:
        self.product.assessment_approvers.add(self.approver)
        self.log.user = self.approver
        self.log.save()
        mock_user.return_value = self.approver
        with self.assertRaises(ValidationError):
            assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None)

    @patch("application.core.services.observations_bulk_actions.user_has_permission", return_value=True)
    @patch("application.core.services.observations_bulk_actions.get_current_user")
    @patch("application.core.services.assessment.get_current_user")
    def test_bulk_approval_blocked_for_non_approver(self, mock_user_assessment, mock_user_bulk, _mock_perm) -> None:
        self.product.assessment_approvers.add(self.approver)
        mock_user_assessment.return_value = self.outsider
        mock_user_bulk.return_value = self.outsider
        with self.assertRaises(ValidationError):
            observation_logs_bulk_approval(
                Assessment_Status.ASSESSMENT_STATUS_REJECTED, "ok", None, None, None, [self.log.pk]
            )
        self.log.refresh_from_db()
        self.assertEqual(self.log.assessment_status, Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL)

    @patch("application.core.services.observations_bulk_actions.user_is_allowed_assessment_approver", return_value=True)
    @patch("application.core.services.observations_bulk_actions.user_has_permission", return_value=True)
    @patch("application.core.services.observations_bulk_actions.get_current_user")
    @patch("application.core.services.assessment.get_current_user")
    def test_bulk_approval_with_edits(self, mock_user_assessment, mock_user_bulk, _mock_perm, _mock_approver) -> None:
        mock_user_assessment.return_value = self.owner
        mock_user_bulk.return_value = self.owner
        remediations = [{"category": "workaround", "text": "Blocked at the gateway"}]

        observation_logs_bulk_approval(
            Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
            "",
            "Edited comment",
            VEX_Justification.JUSTIFICATION_COMPONENT_NOT_PRESENT,
            remediations,
            [self.log.pk],
        )

        self.log.refresh_from_db()
        self.assertEqual(Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS, self.log.assessment_status)
        self.assertEqual("Edited comment", self.log.comment)
        self.assertEqual(VEX_Justification.JUSTIFICATION_COMPONENT_NOT_PRESENT, self.log.vex_justification)
        self.assertEqual(remediations, self.log.vex_remediations)

    @patch("application.core.services.observations_bulk_actions.user_is_allowed_assessment_approver", return_value=True)
    @patch("application.core.services.observations_bulk_actions.user_has_permission", return_value=True)
    @patch("application.core.services.observations_bulk_actions.get_current_user")
    @patch("application.core.services.assessment.get_current_user")
    def test_bulk_approval_with_edits_keeps_the_comment(
        self, mock_user_assessment, mock_user_bulk, _mock_perm, _mock_approver
    ) -> None:
        mock_user_assessment.return_value = self.owner
        mock_user_bulk.return_value = self.owner
        comment = self.log.comment

        observation_logs_bulk_approval(
            Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
            "",
            None,
            VEX_Justification.JUSTIFICATION_COMPONENT_NOT_PRESENT,
            None,
            [self.log.pk],
        )

        self.log.refresh_from_db()
        self.assertEqual(comment, self.log.comment)
        self.assertEqual(VEX_Justification.JUSTIFICATION_COMPONENT_NOT_PRESENT, self.log.vex_justification)


class TestSaveAssessmentApprovalNotification(BaseTestCase):
    """The notification for assessments that need approval is triggered by save_assessment()."""

    def setUp(self) -> None:
        super().setUp()
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)
        self.product = Product.objects.get(pk=1)
        self.observation = Observation.objects.get(pk=4)

    def _save_assessment(self) -> None:
        save_assessment(
            observation=self.observation,
            new_severity=Severity.SEVERITY_HIGH,
            new_status=None,
            new_priority=None,
            new_priority_changed=False,
            comment="comment",
            new_vex_justification=None,
            new_vex_remediations=None,
            new_risk_acceptance_expiry_date=None,
        )

    @patch("application.core.services.assessment.send_assessment_approval_notification")
    def test_assessment_that_needs_approval_is_notified(self, mock_send) -> None:
        self.product.assessments_need_approval = True
        self.product.save()

        self._save_assessment()

        mock_send.assert_called_once()
        observation_log = mock_send.call_args.args[0]
        self.assertEqual(Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL, observation_log.assessment_status)
        self.assertEqual(self.observation, observation_log.observation)

    @patch("application.core.services.assessment.propagate_assessment")
    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    @patch("application.core.services.assessment.Rule_Engine")
    @patch("application.core.services.assessment.send_assessment_approval_notification")
    def test_auto_approved_assessment_is_not_notified(
        self, mock_send, _mock_rule_engine, _mock_security_gate, _mock_issue_tracker, _mock_propagate
    ) -> None:
        self._save_assessment()

        mock_send.assert_not_called()


class TestAssessmentWebhookEvents(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)
        self.log = Observation_Log.objects.get(pk=1)
        self.log.assessment_status = Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL
        self.log.severity = Severity.SEVERITY_HIGH
        self.log.status = Status.STATUS_IN_REVIEW
        self.log.save()
        self.approver = User.objects.get(pk=3)

    @patch("application.core.services.assessment.emit_assessment_event")
    @patch("application.core.services.assessment.send_assessment_approval_notification")
    def test_save_assessment_needing_approval_emits_requested(self, _mock_send, mock_emit) -> None:
        product = Product.objects.get(pk=1)
        product.assessments_need_approval = True
        product.save()

        save_assessment(
            observation=Observation.objects.get(pk=4),
            new_severity=Severity.SEVERITY_HIGH,
            new_status=None,
            new_priority=None,
            new_priority_changed=False,
            comment="comment",
            new_vex_justification=None,
            new_vex_remediations=None,
            new_risk_acceptance_expiry_date=None,
        )

        mock_emit.assert_called_once()
        self.assertEqual(Webhook_Event_Type.ASSESSMENT_APPROVAL_REQUESTED, mock_emit.call_args.args[0])
        self.assertEqual(
            Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL, mock_emit.call_args.args[1].assessment_status
        )

    @patch("application.core.services.assessment.emit_observation_event")
    @patch("application.core.services.assessment.emit_assessment_event")
    @patch("application.core.services.assessment.send_assessment_approval_receipt_notification")
    @patch("application.core.services.assessment.get_current_user")
    def test_rejection_emits_decided_with_the_decision(
        self, mock_user, _mock_receipt, mock_emit, mock_emit_obs
    ) -> None:
        mock_user.return_value = self.approver
        statuses = []
        mock_emit.side_effect = lambda event_type, log: statuses.append((event_type, log.assessment_status))

        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "not ok", None, None, None)

        self.assertEqual(
            [(Webhook_Event_Type.ASSESSMENT_APPROVAL_DECIDED, Assessment_Status.ASSESSMENT_STATUS_REJECTED)], statuses
        )
        mock_emit_obs.assert_not_called()
        audit_event = Product_Audit_Event.objects.get(object_type="Assessment")
        self.assertEqual(self.log.observation.product_id, audit_event.product_id)
        self.assertEqual(self.log.observation.pk, audit_event.object_id)
        self.assertEqual(Assessment_Status.ASSESSMENT_STATUS_REJECTED, audit_event.action)
        self.assertEqual({"rejection_remark": {"old": "", "new": "not ok"}}, audit_event.changes)

    @patch("application.core.services.assessment.propagate_assessment")
    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    @patch("application.core.services.assessment.emit_observation_event")
    @patch("application.core.services.assessment.emit_assessment_event")
    @patch("application.core.services.assessment.send_assessment_approval_receipt_notification")
    @patch("application.core.services.assessment.get_current_user")
    def test_approval_into_in_review_emits_decided_and_review_requested(
        self, mock_user, _mock_receipt, mock_emit, mock_emit_obs, _gate, _tracker, _propagate
    ) -> None:
        mock_user.return_value = self.approver

        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_APPROVED, None, None, None, None)

        mock_emit.assert_called_once_with(Webhook_Event_Type.ASSESSMENT_APPROVAL_DECIDED, self.log)
        mock_emit_obs.assert_called_once_with(Webhook_Event_Type.OBSERVATION_REVIEW_REQUESTED, self.log.observation)

    @patch("application.core.services.assessment.propagate_assessment")
    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    @patch("application.core.services.assessment.emit_observation_event")
    @patch("application.core.services.assessment.emit_assessment_event")
    @patch("application.core.services.assessment.send_assessment_approval_receipt_notification")
    @patch("application.core.services.assessment.get_current_user")
    def test_approval_with_edits_records_edits(self, mock_user, *_mocks) -> None:
        mock_user.return_value = self.approver
        self.log.vex_justification = "component_not_present"
        self.log.save()

        # The VEX justification is unchanged, so it is not an edit
        assessment_approval(
            self.log,
            Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
            None,
            "edited comment",
            "component_not_present",
            None,
        )

        self.log.refresh_from_db()
        self.assertEqual("edited comment", self.log.comment)
        audit_event = Product_Audit_Event.objects.get(object_type="Assessment")
        self.assertEqual(Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS, audit_event.action)
        self.assertEqual({"comment": {"old": "Set by parser", "new": "edited comment"}}, audit_event.changes)


class TestSaveAssessmentExpiryDateApproval(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)
        product = Product.objects.get(pk=1)
        product.assessments_need_approval = True
        product.save()
        self.expiry_date = timezone.now().date() + timedelta(days=30)
        self.observation = Observation.objects.get(pk=4)
        self.observation.assessment_status = Status.STATUS_RISK_ACCEPTED
        self.observation.current_status = Status.STATUS_RISK_ACCEPTED
        self.observation.risk_acceptance_expiry_date = self.expiry_date
        self.observation.save()

    def _save_assessment(self, new_risk_acceptance_expiry_date: Optional[date]) -> Observation_Log:
        save_assessment(
            observation=self.observation,
            new_severity=None,
            new_status=None,
            new_priority=None,
            new_priority_changed=False,
            comment="comment",
            new_vex_justification=None,
            new_vex_remediations=None,
            new_risk_acceptance_expiry_date=new_risk_acceptance_expiry_date,
        )
        return Observation_Log.objects.filter(observation=self.observation).latest("id")

    @patch("application.core.services.assessment.send_assessment_approval_notification")
    def test_changed_expiry_date_needs_approval(self, _mock_send) -> None:
        new_expiry_date = self.expiry_date + timedelta(days=365)

        observation_log = self._save_assessment(new_expiry_date)

        self.assertEqual(Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL, observation_log.assessment_status)
        self.assertEqual(new_expiry_date, observation_log.risk_acceptance_expiry_date)
        self.observation.refresh_from_db()
        self.assertEqual(self.expiry_date, self.observation.risk_acceptance_expiry_date)

    @patch("application.core.services.assessment.propagate_assessment")
    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    @patch("application.core.services.assessment.Rule_Engine")
    def test_unchanged_expiry_date_is_auto_approved(self, *_mocks) -> None:
        observation_log = self._save_assessment(self.expiry_date)

        self.assertEqual(Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED, observation_log.assessment_status)

    @patch("application.core.services.assessment.send_assessment_approval_notification")
    def test_removed_expiry_date_needs_approval(self, _mock_send) -> None:
        observation_log = self._save_assessment(None)

        self.assertEqual(Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL, observation_log.assessment_status)
        self.observation.refresh_from_db()
        self.assertEqual(self.expiry_date, self.observation.risk_acceptance_expiry_date)

    @patch("application.core.services.assessment.propagate_assessment")
    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    @patch("application.core.services.assessment.send_assessment_approval_receipt_notification")
    @patch("application.core.services.assessment.user_is_allowed_assessment_approver", return_value=True)
    @patch("application.core.services.assessment.get_current_user")
    @patch("application.core.services.assessment.send_assessment_approval_notification")
    def test_approved_removal_of_expiry_date(self, _mock_send, mock_user, *_mocks) -> None:
        mock_user.return_value = User.objects.get(pk=2)
        observation_log = self._save_assessment(None)

        mock_user.return_value = User.objects.get(pk=3)
        assessment_approval(observation_log, Assessment_Status.ASSESSMENT_STATUS_APPROVED, None, None, None, None)

        self.observation.refresh_from_db()
        self.assertIsNone(self.observation.risk_acceptance_expiry_date)
        self.assertEqual(Status.STATUS_RISK_ACCEPTED, self.observation.current_status)


class TestAssessmentApprovalReceiptNotification(BaseTestCase):
    """The receipt for the author of the assessment is triggered by assessment_approval()."""

    def setUp(self) -> None:
        super().setUp()
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)
        # Observation log 1 belongs to observation 1 / product 1, authored by user 2.
        self.log = Observation_Log.objects.get(pk=1)
        self.log.assessment_status = Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL
        self.log.save()
        self.approver = User.objects.get(pk=3)

    @patch("application.core.services.assessment.send_assessment_approval_receipt_notification")
    @patch("application.core.services.assessment.get_current_user")
    def test_receipt_after_rejection(self, mock_user, mock_send) -> None:
        mock_user.return_value = self.approver

        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "not ok", None, None, None)

        mock_send.assert_called_once_with(self.log)
        self.assertEqual(Assessment_Status.ASSESSMENT_STATUS_REJECTED, self.log.assessment_status)

    @patch("application.core.services.assessment.propagate_assessment")
    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    @patch("application.core.services.assessment.send_assessment_approval_receipt_notification")
    @patch("application.core.services.assessment.get_current_user")
    def test_receipt_after_approval(
        self, mock_user, mock_send, _mock_security_gate, _mock_issue_tracker, _mock_propagate
    ) -> None:
        mock_user.return_value = self.approver

        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_APPROVED, None, None, None, None)

        mock_send.assert_called_once_with(self.log)
        self.assertEqual(Assessment_Status.ASSESSMENT_STATUS_APPROVED, self.log.assessment_status)


class TestAssessmentApprovalReviewNotification(BaseTestCase):
    """An approved assessment that sets the status to "In review" applies it without writing a
    new observation log, so assessment_approval() has to send the review notification itself."""

    def setUp(self) -> None:
        super().setUp()
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)
        # Observation log 1 belongs to observation 1 / product 1, authored by user 2.
        self.log = Observation_Log.objects.get(pk=1)
        self.log.assessment_status = Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL
        self.log.severity = Severity.SEVERITY_HIGH
        self.log.status = Status.STATUS_IN_REVIEW
        self.log.save()
        self.approver = User.objects.get(pk=3)

    @patch("application.core.services.assessment.propagate_assessment")
    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    @patch("application.core.services.assessment.send_assessment_approval_receipt_notification")
    @patch("application.core.services.assessment.send_observation_review_notification")
    @patch("application.core.services.assessment.get_current_user")
    def test_review_notification_after_approval(
        self, mock_user, mock_send_review, _mock_receipt, _mock_security_gate, _mock_issue_tracker, _mock_propagate
    ) -> None:
        mock_user.return_value = self.approver

        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_APPROVED, None, None, None, None)

        self.log.observation.refresh_from_db()
        self.assertEqual(Status.STATUS_IN_REVIEW, self.log.observation.current_status)
        mock_send_review.assert_called_once_with(self.log.observation)

    @patch("application.core.services.assessment.send_assessment_approval_receipt_notification")
    @patch("application.core.services.assessment.send_observation_review_notification")
    @patch("application.core.services.assessment.get_current_user")
    def test_no_review_notification_after_rejection(self, mock_user, mock_send_review, _mock_receipt) -> None:
        mock_user.return_value = self.approver

        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_REJECTED, "not ok", None, None, None)

        mock_send_review.assert_not_called()


class TestAssessmentApprovalMarksProductAsChanged(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)
        # Observation log 1 belongs to observation 1 / product 1, authored by user 2.
        self.log = Observation_Log.objects.get(pk=1)
        self.log.assessment_status = Assessment_Status.ASSESSMENT_STATUS_NEEDS_APPROVAL
        self.log.status = Status.STATUS_FALSE_POSITIVE
        self.log.save()
        self.approver = User.objects.get(pk=3)
        self.last_change = timezone.now() - timedelta(days=1)
        Product.objects.filter(pk=self.log.observation.product.pk).update(last_observation_change=self.last_change)
        self.log.observation.product.refresh_from_db()

    @patch("application.core.services.assessment.propagate_assessment")
    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    @patch("application.core.services.assessment.send_assessment_approval_receipt_notification")
    @patch("application.core.services.assessment.get_current_user")
    def test_approval_marks_product_as_changed(
        self, mock_user, _mock_receipt, _mock_security_gate, _mock_issue_tracker, _mock_propagate
    ) -> None:
        mock_user.return_value = self.approver

        assessment_approval(self.log, Assessment_Status.ASSESSMENT_STATUS_APPROVED, None, None, None, None)

        product = Product.objects.get(pk=self.log.observation.product.pk)
        self.assertEqual(Status.STATUS_FALSE_POSITIVE, self.log.observation.current_status)
        self.assertGreater(product.last_observation_change, self.last_change)


class TestLastAssessment(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)
        self.product = Product.objects.get(pk=1)
        self.observation = Observation.objects.get(pk=4)

    def _save_assessment(self, new_status: Optional[str], comment: str = "comment") -> None:
        save_assessment(
            observation=self.observation,
            new_severity=None,
            new_status=new_status,
            new_priority=None,
            new_priority_changed=False,
            comment=comment,
            new_vex_justification=None,
            new_vex_remediations=None,
            new_risk_acceptance_expiry_date=None,
        )

    @patch("application.core.services.assessment.propagate_assessment")
    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    @patch("application.core.services.assessment.Rule_Engine")
    def test_assessment_without_changes(self, *_mocks) -> None:
        self._save_assessment(None)

        self.observation.refresh_from_db()
        self.assertIsNotNone(self.observation.last_assessment)

    @patch("application.core.services.assessment.propagate_assessment")
    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    @patch("application.core.services.assessment.Rule_Engine")
    def test_expiry_is_no_assessment(self, *_mocks) -> None:
        self.observation.last_assessment = timezone.now()
        self.observation.save()

        self._save_assessment(None, Observation_Log_Comment.COMMENT_RISK_ACCEPTANCE_EXPIRED)

        self.observation.refresh_from_db()
        self.assertIsNone(self.observation.last_assessment)

    @patch("application.core.services.assessment.send_assessment_approval_notification")
    def test_assessment_that_needs_approval(self, _mock_send) -> None:
        self.product.assessments_need_approval = True
        self.product.save()

        self._save_assessment(Status.STATUS_FALSE_POSITIVE)

        self.observation.refresh_from_db()
        self.assertEqual(Status.STATUS_OPEN, self.observation.current_status)
        self.assertIsNotNone(self.observation.last_assessment)

    @patch("application.core.services.assessment.push_observation_to_issue_tracker")
    @patch("application.core.services.assessment.check_security_gate")
    def test_removed_assessment(self, *_mocks) -> None:
        self.observation.assessment_status = Status.STATUS_FALSE_POSITIVE
        self.observation.last_assessment = timezone.now()
        self.observation.save()

        remove_assessment(self.observation, "comment", propagate=False)

        self.observation.refresh_from_db()
        self.assertIsNone(self.observation.last_assessment)
