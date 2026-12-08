from unittest.mock import patch

from application.access_control.models import User
from application.authorization.services.roles_permissions import Roles
from application.commons.models import Settings
from application.core.api.serializers_product import ProductMemberSerializer
from application.core.models import Product
from application.notifications.models import Product_Notification
from application.notifications.services.product_notification import (
    get_or_create_template,
)
from application.notifications.services.send_notifications_product_member import (
    send_member_added_notification,
)
from unittests.base_test_case import BaseTestCase

MODULE = "application.notifications.services.send_notifications_product_member"
CORE_API_MODULE = "application.core.api.serializers_product"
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

    def _add_member(self, user: User, product: Product) -> None:
        with patch(f"{CORE_API_MODULE}.get_current_user", return_value=None):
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

        serializer = ProductMemberSerializer()
        with patch(f"{CORE_API_MODULE}.get_current_user", return_value=None):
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

    @patch(f"{MODULE}.send_email_notification_background")
    def test_email_sent_for_product_group(self, mock_send_background):
        user = User.objects.create(username="group_member@example.com", email="group_member@example.com")
        product_group = Product.objects.create(name="product_group_notification", is_product_group=True)
        self._opt_in(user)

        serializer = ProductMemberSerializer()
        with patch(f"{CORE_API_MODULE}.get_current_user", return_value=None):
            serializer.create({"product": product_group, "user": user, "role": Roles.Maintainer})

        mock_send_background.assert_called_once()
        self.assertEqual("product group", mock_send_background.call_args.kwargs["product_kind"])
        self.assertEqual("Maintainer", mock_send_background.call_args.kwargs["role_name"])

    @patch(f"{MODULE}.send_email_notification_background")
    def test_no_email_when_product_override_is_off(self, mock_send_background):
        user, product = self._create_member_data()
        self._opt_in(user)
        Product_Notification.objects.create(product=product, user=user, member_added=False)

        self._add_member(user, product)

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
