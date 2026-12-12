from datetime import timedelta
from unittest.mock import patch

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from application.access_control.models import User
from application.authorization.services.roles_permissions import Roles
from application.commons.models import Settings
from application.core.models import Product, Product_Invitation, Product_Member
from application.core.services.product_invitation import (
    create_invitation,
    expire_due_invitations,
    product_invitation_accept,
)
from application.core.types import Product_Invitation_Status
from unittests.base_test_case import BaseTestCase

MODULE = "application.core.services.product_invitation"


def _set_feature_email_invitations(enabled: bool) -> None:
    settings = Settings.load()
    settings.feature_email_invitations = enabled
    settings.save()


class CreateInvitationTestCase(BaseTestCase):
    def test_create_invitation(self):
        user = User.objects.create(username="inviter@example.com")
        product = Product.objects.create(name="product_create_invitation")

        invitation = create_invitation(product, "  Invitee@Example.COM ", Roles.Writer, user)

        self.assertEqual(product, invitation.product)
        self.assertEqual("invitee@example.com", invitation.email)
        self.assertEqual(Roles.Writer, invitation.role)
        self.assertEqual(user, invitation.invited_by)
        self.assertEqual(Product_Invitation_Status.INVITATION_STATUS_PENDING, invitation.status)
        self.assertAlmostEqual(timezone.now() + timedelta(days=7), invitation.expires_at, delta=timedelta(minutes=1))

    def test_create_invitation_duplicate_open_invitation_raises_validation_error(self):
        user = User.objects.create(username="inviter_duplicate@example.com")
        product = Product.objects.create(name="product_duplicate_invitation")
        create_invitation(product, "invitee@example.com", Roles.Writer, user)

        with self.assertRaises(ValidationError):
            create_invitation(product, "INVITEE@example.com", Roles.Maintainer, user)

    @patch(f"{MODULE}.send_member_added_notification")
    def test_create_invitation_for_existing_user_adds_member(self, mock_send_member_added_notification):
        inviter = User.objects.create(username="inviter_existing_user@example.com")
        invitee = User.objects.create(username="existing_user", email="Existing.User@Example.com")
        product = Product.objects.create(name="product_existing_user")

        invitation = create_invitation(product, "existing.user@example.com", Roles.Writer, inviter)

        self.assertEqual(Product_Invitation_Status.INVITATION_STATUS_ACCEPTED, invitation.status)
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_ACCEPTED,
            Product_Invitation.objects.get(pk=invitation.pk).status,
        )
        self.assertEqual(Roles.Writer, Product_Member.objects.get(product=product, user=invitee).role)
        mock_send_member_added_notification.assert_called_once_with(invitee, product, Roles.Writer)

    @patch(f"{MODULE}.send_member_added_notification")
    def test_create_invitation_for_ambiguous_email_stays_pending(self, mock_send_member_added_notification):
        User.objects.create(username="twin_1", email="twin@example.com")
        User.objects.create(username="twin_2", email="twin@example.com")
        product = Product.objects.create(name="product_ambiguous_email")

        invitation = create_invitation(product, "twin@example.com", Roles.Writer, None)

        self.assertEqual(Product_Invitation_Status.INVITATION_STATUS_PENDING, invitation.status)
        self.assertFalse(Product_Member.objects.filter(product=product).exists())
        mock_send_member_added_notification.assert_not_called()

    def test_create_invitation_after_unprocessed_expiry(self):
        # The periodic task has not flipped the status yet, the invitation is already over
        product = Product.objects.create(name="product_reinvite")
        old_invitation = create_invitation(product, "reinvite@example.com", Roles.Writer, None)
        Product_Invitation.objects.filter(pk=old_invitation.pk).update(expires_at=timezone.now() - timedelta(hours=1))

        new_invitation = create_invitation(product, "reinvite@example.com", Roles.Writer, None)

        self.assertEqual(Product_Invitation_Status.INVITATION_STATUS_PENDING, new_invitation.status)
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_EXPIRED,
            Product_Invitation.objects.get(pk=old_invitation.pk).status,
        )


class ProductInvitationAcceptTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        _set_feature_email_invitations(True)

    @patch(f"{MODULE}.send_member_added_notification")
    def test_accept_does_nothing_when_feature_disabled(self, mock_send_member_added_notification):
        product = Product.objects.create(name="product_accept_disabled")
        invitation = create_invitation(product, "disabled@example.com", Roles.Writer, None)
        user = User.objects.create(username="disabled@example.com", email="disabled@example.com")
        _set_feature_email_invitations(False)

        self.assertEqual([], product_invitation_accept(user))

        self.assertFalse(Product_Member.objects.filter(product=product, user=user).exists())
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_PENDING,
            Product_Invitation.objects.get(pk=invitation.pk).status,
        )
        mock_send_member_added_notification.assert_not_called()

    @patch(f"{MODULE}.send_member_added_notification")
    def test_accept_creates_member_and_accepts_invitation(self, mock_send_member_added_notification):
        product = Product.objects.create(name="product_accept")
        invitation = create_invitation(product, "invitee@example.com", Roles.Writer, None)
        user = User.objects.create(username="invitee@example.com", email="invitee@example.com")

        created_members = product_invitation_accept(user)

        self.assertEqual(1, len(created_members))
        product_member = Product_Member.objects.get(product=product, user=user)
        self.assertEqual(Roles.Writer, product_member.role)
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_ACCEPTED,
            Product_Invitation.objects.get(pk=invitation.pk).status,
        )
        mock_send_member_added_notification.assert_called_once_with(user, product, Roles.Writer)

    @patch(f"{MODULE}.send_member_added_notification")
    def test_accept_multiple_invitations_in_one_call(self, mock_send_member_added_notification):
        product_1 = Product.objects.create(name="product_multi_1")
        product_2 = Product.objects.create(name="product_multi_2")
        invitation_1 = create_invitation(product_1, "multi@example.com", Roles.Reader, None)
        invitation_2 = create_invitation(product_2, "Multi@Example.com", Roles.Writer, None)
        user = User.objects.create(username="multi@example.com", email="multi@example.com")

        created_members = product_invitation_accept(user)

        self.assertEqual(2, len(created_members))
        self.assertEqual(Roles.Reader, Product_Member.objects.get(product=product_1, user=user).role)
        self.assertEqual(Roles.Writer, Product_Member.objects.get(product=product_2, user=user).role)
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_ACCEPTED,
            Product_Invitation.objects.get(pk=invitation_1.pk).status,
        )
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_ACCEPTED,
            Product_Invitation.objects.get(pk=invitation_2.pk).status,
        )
        self.assertEqual(2, mock_send_member_added_notification.call_count)

    @patch(f"{MODULE}.send_member_added_notification")
    def test_accept_keeps_existing_membership_role(self, mock_send_member_added_notification):
        product = Product.objects.create(name="product_existing_member")
        invitation = create_invitation(product, "existing@example.com", Roles.Writer, None)
        user = User.objects.create(username="existing@example.com", email="existing@example.com")
        Product_Member.objects.create(product=product, user=user, role=Roles.Maintainer)

        created_members = product_invitation_accept(user)

        self.assertEqual(0, len(created_members))
        self.assertEqual(1, Product_Member.objects.filter(product=product, user=user).count())
        self.assertEqual(Roles.Maintainer, Product_Member.objects.get(product=product, user=user).role)
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_ACCEPTED,
            Product_Invitation.objects.get(pk=invitation.pk).status,
        )
        mock_send_member_added_notification.assert_not_called()

    @patch(f"{MODULE}.send_member_added_notification")
    def test_accept_ignores_expired_invitation(self, mock_send_member_added_notification):
        product = Product.objects.create(name="product_expired_invitation")
        invitation = create_invitation(product, "expired@example.com", Roles.Writer, None)
        user = User.objects.create(username="expired@example.com", email="expired@example.com")
        Product_Invitation.objects.filter(pk=invitation.pk).update(expires_at=timezone.now() - timedelta(days=1))

        created_members = product_invitation_accept(user)

        self.assertEqual(0, len(created_members))
        self.assertFalse(Product_Member.objects.filter(product=product, user=user).exists())
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_PENDING,
            Product_Invitation.objects.get(pk=invitation.pk).status,
        )
        mock_send_member_added_notification.assert_not_called()

        expired_count = expire_due_invitations()

        self.assertEqual(1, expired_count)
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_EXPIRED,
            Product_Invitation.objects.get(pk=invitation.pk).status,
        )
        self.assertEqual(0, len(product_invitation_accept(user)))
        self.assertFalse(Product_Member.objects.filter(product=product, user=user).exists())

    @patch(f"{MODULE}.send_member_added_notification")
    def test_accept_ignores_revoked_invitation(self, mock_send_member_added_notification):
        product = Product.objects.create(name="product_revoked_invitation")
        invitation = create_invitation(product, "revoked@example.com", Roles.Writer, None)
        user = User.objects.create(username="revoked@example.com", email="revoked@example.com")
        Product_Invitation.objects.filter(pk=invitation.pk).update(
            status=Product_Invitation_Status.INVITATION_STATUS_REVOKED
        )

        created_members = product_invitation_accept(user)

        self.assertEqual(0, len(created_members))
        self.assertFalse(Product_Member.objects.filter(product=product, user=user).exists())
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_REVOKED,
            Product_Invitation.objects.get(pk=invitation.pk).status,
        )
        mock_send_member_added_notification.assert_not_called()


class ExpireDueInvitationsTestCase(BaseTestCase):
    def test_expire_due_invitations_flips_and_counts(self):
        user = User.objects.create(username="inviter_expire@example.com")
        product = Product.objects.create(name="product_expire_due")
        invitation_expired = create_invitation(product, "expired@example.com", Roles.Writer, user)
        Product_Invitation.objects.filter(pk=invitation_expired.pk).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        invitation_open = create_invitation(product, "open@example.com", Roles.Writer, user)

        expired_count = expire_due_invitations()

        self.assertEqual(1, expired_count)
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_EXPIRED,
            Product_Invitation.objects.get(pk=invitation_expired.pk).status,
        )
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_PENDING,
            Product_Invitation.objects.get(pk=invitation_open.pk).status,
        )

    def test_expire_due_invitations_no_pending_invitations(self):
        user = User.objects.create(username="inviter_empty@example.com")
        product = Product.objects.create(name="product_expire_empty")
        invitation_accepted = create_invitation(product, "accepted@example.com", Roles.Writer, user)
        Product_Invitation.objects.filter(pk=invitation_accepted.pk).update(
            status=Product_Invitation_Status.INVITATION_STATUS_ACCEPTED,
            expires_at=timezone.now() - timedelta(days=1),
        )

        self.assertEqual(0, expire_due_invitations())


class AcceptInvitationGuardTestCase(BaseTestCase):
    def test_accept_with_empty_email_returns_nothing(self):
        user = User.objects.create(username="no_email@example.com", email="")
        inviter = User.objects.create(username="inviter_no_email@example.com")
        product = Product.objects.create(name="product_no_email")
        invitation = create_invitation(product, "someone@example.com", Roles.Writer, inviter)

        self.assertEqual([], product_invitation_accept(user))
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_PENDING,
            Product_Invitation.objects.get(pk=invitation.pk).status,
        )
        self.assertFalse(Product_Member.objects.filter(product=product, user=user).exists())
