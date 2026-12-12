from datetime import timedelta
from typing import Optional
from unittest.mock import patch

from django.utils import timezone

from application.access_control.models import User
from application.authorization.services.roles_permissions import Roles
from application.commons.models import Settings
from application.core.api.serializers_product import ProductMemberSerializer
from application.core.models import Product, Product_Invitation
from application.notifications.models import Product_Notification
from application.notifications.services.product_notification import (
    create_product_notification_override,
    get_or_create_template,
)
from application.notifications.services.send_notifications_product_member import (
    send_invitation_notification,
    send_member_added_notification,
)
from unittests.base_test_case import BaseTestCase

MODULE = "application.notifications.services.send_notifications_product_member"
ALL_USERS_SETTINGS = Settings(member_added_notification_all_users=True)


class SendMemberAddedNotificationTestCase(BaseTestCase):
    def _create_member_data(self) -> tuple[User, Product]:
        user = User.objects.create(
            username="member_user@example.com", email="member_user@example.com", first_name="Jane"
        )
        product = Product.objects.create(name="product_member_notification")
        return user, product

    def _opt_in(self, user: User) -> None:
        template = get_or_create_template(user)
        template.member_added = True
        template.save()

    def _add_member(self, user: User, product: Product, added_by: Optional[User] = None) -> None:
        with patch(f"{MODULE}.get_current_user", return_value=added_by):
            ProductMemberSerializer().create({"product": product, "user": user, "role": Roles.Writer})

    @patch(f"{MODULE}.send_email_notification_background")
    def test_no_email_by_default(self, mock_send_background):
        user, product = self._create_member_data()

        self._add_member(user, product)

        mock_send_background.assert_not_called()

    @patch(f"{MODULE}.send_email_notification_background")
    def test_email_sent_on_direct_member_add(self, mock_send_background):
        user, product = self._create_member_data()
        self._opt_in(user)

        admin = User.objects.create(username="admin_user@example.com", first_name="Ada", last_name="Admin")

        serializer = ProductMemberSerializer()
        with patch(f"{MODULE}.get_current_user", return_value=admin):
            product_member = serializer.create({"product": product, "user": user, "role": Roles.Writer})

        self.assertEqual(user.pk, product_member.user.pk)
        mock_send_background.assert_called_once()
        call_args = mock_send_background.call_args
        self.assertEqual(user.email, call_args.args[0])
        self.assertIn("Writer", call_args.args[1])
        self.assertEqual("email/product_member.tpl", call_args.args[2])
        self.assertEqual(product.name, call_args.kwargs["product_name"])
        self.assertEqual("Writer", call_args.kwargs["role_name"])
        self.assertEqual("product", call_args.kwargs["product_kind"])
        self.assertEqual("Ada Admin", call_args.kwargs["added_by"])

    @patch(f"{MODULE}.send_email_notification_background")
    def test_email_sent_for_product_group(self, mock_send_background):
        user = User.objects.create(username="group_member@example.com", email="group_member@example.com")
        product_group = Product.objects.create(name="product_group_notification", is_product_group=True)
        self._opt_in(user)

        with patch(f"{MODULE}.get_current_user", return_value=None):
            ProductMemberSerializer().create({"product": product_group, "user": user, "role": Roles.Maintainer})

        mock_send_background.assert_called_once()
        self.assertEqual("product group", mock_send_background.call_args.kwargs["product_kind"])
        self.assertEqual("Maintainer", mock_send_background.call_args.kwargs["role_name"])

    @patch(f"{MODULE}.send_email_notification_background")
    def test_product_group_override_is_ignored(self, mock_send_background):
        user, product = self._create_member_data()
        product_group = Product.objects.create(name="product_group_override", is_product_group=True)
        product.product_group = product_group
        product.save()
        # The override copies the default settings from before the opt-in, it can't be changed later
        create_product_notification_override(product_group, user)
        self._opt_in(user)

        self._add_member(user, product)

        self.assertFalse(Product_Notification.objects.get(product=product_group, user=user).member_added)
        mock_send_background.assert_called_once()

    @patch(f"{MODULE}.send_email_notification_background")
    def test_no_email_when_adding_yourself(self, mock_send_background):
        user, product = self._create_member_data()
        self._opt_in(user)

        self._add_member(user, product, added_by=user)

        mock_send_background.assert_not_called()

    @patch(f"{MODULE}.send_email_notification_background")
    def test_email_sent_to_all_users_by_setting(self, mock_send_background):
        user, product = self._create_member_data()

        with patch(f"{MODULE}.Settings.load", return_value=ALL_USERS_SETTINGS):
            send_member_added_notification(user, product, Roles.Writer)

        mock_send_background.assert_called_once()

    @patch(f"{MODULE}.Settings.load", return_value=ALL_USERS_SETTINGS)
    @patch(f"{MODULE}.send_email_notification_background")
    def test_no_email_when_notification_inactive(self, mock_send_background, _):
        user, product = self._create_member_data()
        user.notification_email_active = False
        user.save()

        send_member_added_notification(user, product, Roles.Writer)

        mock_send_background.assert_not_called()

    @patch(f"{MODULE}.Settings.load", return_value=ALL_USERS_SETTINGS)
    @patch(f"{MODULE}.send_email_notification_background")
    def test_no_email_when_no_email_address(self, mock_send_background, _):
        user, product = self._create_member_data()
        user.email = ""
        user.save()

        send_member_added_notification(user, product, Roles.Writer)

        mock_send_background.assert_not_called()

    @patch(f"{MODULE}.Settings.load", return_value=ALL_USERS_SETTINGS)
    @patch(f"{MODULE}.send_email_notification_background")
    def test_no_email_when_user_inactive(self, mock_send_background, _):
        user, product = self._create_member_data()
        user.is_active = False
        user.save()

        send_member_added_notification(user, product, Roles.Writer)

        mock_send_background.assert_not_called()

    @patch(f"{MODULE}.Settings.load", return_value=ALL_USERS_SETTINGS)
    @patch(f"{MODULE}.send_email_notification_background")
    def test_email_contains_first_name_and_url(self, mock_send_background, _):
        user, product = self._create_member_data()

        with patch(f"{MODULE}.get_base_url_frontend", return_value="https://secobserve.example.com/"):
            send_member_added_notification(user, product, Roles.Writer)

        mock_send_background.assert_called_once()
        kwargs = mock_send_background.call_args.kwargs
        self.assertEqual(" Jane", kwargs["first_name"])
        self.assertEqual(f"https://secobserve.example.com/#/products/{product.pk}/show", kwargs["url"])

    @patch(f"{MODULE}.send_email_notification_background")
    def test_invitation_email(self, mock_send_background):
        inviter, product = self._create_member_data()
        invitation = Product_Invitation.objects.create(
            product=product,
            email="invitee@example.com",
            role=Roles.Writer,
            invited_by=inviter,
            expires_at=timezone.now() + timedelta(days=7),
        )

        with patch(f"{MODULE}.get_base_url_frontend", return_value="https://secobserve.example.com/"):
            send_invitation_notification(invitation)

        mock_send_background.assert_called_once()
        call_args = mock_send_background.call_args
        self.assertEqual("invitee@example.com", call_args.args[0])
        self.assertEqual("email/product_invitation.tpl", call_args.args[2])
        # The greeting must not use the name of the inviter
        self.assertNotIn("first_name", call_args.kwargs)
        self.assertEqual(inviter.full_name, call_args.kwargs["invited_by"])
        self.assertEqual(f"https://secobserve.example.com/#/products/{product.pk}/show", call_args.kwargs["url"])
        self.assertEqual(invitation.expires_at, call_args.kwargs["expires_at"])

    @patch.dict("os.environ", {"OIDC_AUTHORITY": ""})
    @patch(f"{MODULE}.send_email_notification_background")
    def test_invitation_email_without_oidc(self, mock_send_background):
        inviter, product = self._create_member_data()
        invitation = Product_Invitation.objects.create(
            product=product,
            email="invitee@example.com",
            role=Roles.Writer,
            invited_by=inviter,
            expires_at=timezone.now() + timedelta(days=7),
        )

        send_invitation_notification(invitation)

        self.assertFalse(mock_send_background.call_args.kwargs["oidc_enabled"])
