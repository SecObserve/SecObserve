from datetime import timedelta
from unittest.mock import patch

from django.utils import timezone

from application.access_control.models import User
from application.authorization.services.roles_permissions import Roles
from application.commons.models import Settings
from application.core.models import Product_Invitation, Product_Member
from application.core.types import Product_Invitation_Status
from application.notifications.services.product_notification import (
    get_or_create_template,
)
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)


def _format_datetime(value) -> str:
    # DRF renders datetimes in the current time zone, not in UTC
    return str(timezone.localtime(value).isoformat())


def _set_feature_email_invitations(enabled: bool) -> None:
    settings = Settings.load()
    settings.feature_email_invitations = enabled
    settings.save()


class TestAuthorizationProductInvitations(TestAuthorizationBase):
    def setUp(self) -> None:
        super().setUp()
        _set_feature_email_invitations(True)

    def test_feature_disabled(self):
        _set_feature_email_invitations(False)

        post_data = {"role": 3, "product": 1, "email": "new_user@example.com"}
        expected_data = "{'message': 'Email invitations are disabled'}"
        self._test_api(APITest("db_internal_write", "post", "/api/product_invitations/", post_data, 403, expected_data))
        self._test_api(APITest("db_admin", "get", "/api/product_invitations/", None, 403, expected_data))

    @patch("application.notifications.services.send_notifications_product_member.send_email_notification_background")
    def test_authorization_product_invitations(self, mock_send_email):
        # A pending invitation has been created directly, db_admin is allowed to list it
        invitation = Product_Invitation.objects.create(
            product_id=2,
            email="existing@example.com",
            role=3,
            invited_by_id=1,
            expires_at=timezone.now() + timedelta(days=7),
        )

        created = _format_datetime(invitation.created)
        expires_at = _format_datetime(invitation.expires_at)

        expected_data = (
            "{'count': 1, 'next': None, 'previous': None, 'results': [{'id': %d, 'product': 2, "
            "'email': 'existing@example.com', 'role': 3, 'invited_by': 1, "
            "'created': '%s', 'expires_at': '%s', 'status': 'Pending', "
            "'product_data': {'id': 2, 'name': 'db_product_external', 'is_product_group': False}}]}"
            % (invitation.pk, created, expires_at)
        )
        self._test_api(
            APITest(
                "db_admin",
                "get",
                "/api/product_invitations/",
                None,
                200,
                expected_data,
            )
        )
        mock_send_email.assert_not_called()

        # db_internal_read (Reader does not have the create member permission) is not allowed to POST
        post_data = {"role": 3, "product": 1, "email": "new_user@example.com"}
        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(
            APITest(
                "db_internal_read",
                "post",
                "/api/product_invitations/",
                post_data,
                403,
                expected_data,
            )
        )

        # db_product_group_user is an internal user, but not a member of product 2, so POST is rejected
        post_data = {"role": 3, "product": 2, "email": "new_user@example.com"}
        self._test_api(
            APITest(
                "db_product_group_user",
                "post",
                "/api/product_invitations/",
                post_data,
                403,
                expected_data,
            )
        )
        mock_send_email.assert_not_called()

        # db_internal_write, Owner (role 5) of product 1, is allowed to POST
        post_data = {"role": 3, "product": 1, "email": "new_user@example.com"}
        self._test_api(
            APITest(
                "db_internal_write",
                "post",
                "/api/product_invitations/",
                post_data,
                201,
                None,
                no_second_user=True,
            )
        )
        invitation = Product_Invitation.objects.filter(product_id=1).latest("id")
        invitation_1_id = invitation.pk
        created_1 = _format_datetime(invitation.created)
        expires_at_1 = _format_datetime(invitation.expires_at)
        expected_data = (
            "{'id': %d, 'product': 1, 'email': 'new_user@example.com', 'role': 3, 'invited_by': 2, "
            "'created': '%s', 'expires_at': '%s', 'status': 'Pending', "
            "'product_data': {'id': 1, 'name': 'db_product_internal', 'is_product_group': False}}"
            % (invitation_1_id, created_1, expires_at_1)
        )
        # The invitation created by the POST is returned by a GET with identical data
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                f"/api/product_invitations/{invitation_1_id}/",
                None,
                200,
                expected_data,
                no_second_user=True,
            )
        )
        self.assertEqual(1, mock_send_email.call_count)
        self.assertEqual("email/product_invitation.tpl", mock_send_email.call_args[0][2])
        self.assertEqual("new_user@example.com", mock_send_email.call_args[0][0])
        mock_send_email.reset_mock()

        # A Maintainer of the product is not permitted to invite a member as Owner
        product_member = Product_Member.objects.get(pk=2)
        product_member.role = Roles.Maintainer
        product_member.save()
        post_data = {"role": 5, "product": 1, "email": "owner_invited@example.com"}
        expected_data = "{'message': 'Non field errors: You are not permitted to add a member as Owner'}"
        self._test_api(
            APITest(
                "db_internal_read",
                "post",
                "/api/product_invitations/",
                post_data,
                400,
                expected_data,
                no_second_user=True,
            )
        )
        product_member.role = Roles.Reader
        product_member.save()
        mock_send_email.assert_not_called()

        # A duplicate pending invitation for the same email address is rejected
        post_data = {"role": 3, "product": 1, "email": "new_user@example.com"}
        expected_data = "{'message': 'An open invitation for this email address already exists for this product'}"
        self._test_api(
            APITest(
                "db_admin",
                "post",
                "/api/product_invitations/",
                post_data,
                400,
                expected_data,
                no_second_user=True,
            )
        )
        mock_send_email.assert_not_called()

        # An email address of a user who is already a member is rejected with a hint to add the user directly
        user = User.objects.get(username="db_internal_read")
        user.email = "db_internal_read@example.com"
        user.save()
        post_data = {"role": 3, "product": 1, "email": "db_internal_read@example.com"}
        expected_data = "{'message': 'Email: The user with this email address is already a member of the product.'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "post",
                "/api/product_invitations/",
                post_data,
                400,
                expected_data,
                no_second_user=True,
            )
        )
        mock_send_email.assert_not_called()

        # Invitations cannot be updated or deleted, only resent or revoked
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                f"/api/product_invitations/{invitation_1_id}/",
                {"role": 2},
                405,
                None,
                no_second_user=True,
            )
        )
        self._test_api(
            APITest(
                "db_internal_write",
                "delete",
                f"/api/product_invitations/{invitation_1_id}/",
                None,
                405,
                None,
                no_second_user=True,
            )
        )

        # Resend the invitation email, created and expires_at must stay unchanged
        before = Product_Invitation.objects.get(pk=invitation_1_id)
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                f"/api/product_invitations/{invitation_1_id}/resend/",
                None,
                204,
                "None",
                no_second_user=True,
            )
        )
        after = Product_Invitation.objects.get(pk=invitation_1_id)
        self.assertEqual(before.created, after.created)
        self.assertEqual(before.expires_at, after.expires_at)
        self.assertEqual(Product_Invitation_Status.INVITATION_STATUS_PENDING, after.status)
        mock_send_email.assert_called_once()
        self.assertEqual("email/product_invitation.tpl", mock_send_email.call_args[0][2])
        self.assertEqual("new_user@example.com", mock_send_email.call_args[0][0])
        mock_send_email.reset_mock()

        # Revoke the invitation sets the status to Revoked
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                f"/api/product_invitations/{invitation_1_id}/revoke/",
                None,
                204,
                "None",
                no_second_user=True,
            )
        )
        invitation = Product_Invitation.objects.get(pk=invitation_1_id)
        self.assertEqual(Product_Invitation_Status.INVITATION_STATUS_REVOKED, invitation.status)
        mock_send_email.assert_not_called()

        expected_data = "{'message': 'Only pending invitations can be resent'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                f"/api/product_invitations/{invitation_1_id}/resend/",
                None,
                400,
                expected_data,
                no_second_user=True,
            )
        )

        expected_data = "{'message': 'Only pending invitations can be revoked'}"
        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                f"/api/product_invitations/{invitation_1_id}/revoke/",
                None,
                400,
                expected_data,
                no_second_user=True,
            )
        )
        mock_send_email.assert_not_called()

        # A revoked invitation can be created again, it is a new pending invitation
        post_data = {"role": 2, "product": 1, "email": "new_user@example.com"}
        self._test_api(
            APITest(
                "db_internal_write",
                "post",
                "/api/product_invitations/",
                post_data,
                201,
                None,
                no_second_user=True,
            )
        )
        invitation = Product_Invitation.objects.filter(product_id=1).latest("id")
        invitation_2_id = invitation.pk
        created_2 = _format_datetime(invitation.created)
        expires_at_2 = _format_datetime(invitation.expires_at)
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_PENDING,
            Product_Invitation.objects.get(pk=invitation_2_id).status,
        )
        self.assertEqual(1, mock_send_email.call_count)
        mock_send_email.reset_mock()

        # List with a product filter returns the invitations of that product, including the history
        expected_data = (
            "{'count': 2, 'next': None, 'previous': None, 'results': [{'id': %d, 'product': 1, "
            "'email': 'new_user@example.com', 'role': 3, 'invited_by': 2, 'created': '%s', "
            "'expires_at': '%s', 'status': 'Revoked', "
            "'product_data': {'id': 1, 'name': 'db_product_internal', 'is_product_group': False}}, "
            "{'id': %d, 'product': 1, "
            "'email': 'new_user@example.com', 'role': 2, 'invited_by': 2, 'created': '%s', "
            "'expires_at': '%s', 'status': 'Pending', "
            "'product_data': {'id': 1, 'name': 'db_product_internal', 'is_product_group': False}}]}"
            % (invitation_1_id, created_1, expires_at_1, invitation_2_id, created_2, expires_at_2)
        )
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/product_invitations/?product=1",
                None,
                200,
                expected_data,
                no_second_user=True,
            )
        )

        # A Reader of the product does not see the invitations and their email addresses
        self._test_api(
            APITest(
                "db_internal_read",
                "get",
                "/api/product_invitations/?product=1",
                None,
                200,
                "{'count': 0, 'next': None, 'previous': None, 'results': []}",
                no_second_user=True,
            )
        )

        # An email address of an existing user who is not a member adds the user directly
        user = User.objects.get(username="db_external")
        user.email = "db_external@example.com"
        user.save()
        template = get_or_create_template(user)
        template.member_added = True
        template.save()
        post_data = {"role": 2, "product": 1, "email": "DB_External@example.com"}
        self._test_api(
            APITest(
                "db_internal_write",
                "post",
                "/api/product_invitations/",
                post_data,
                201,
                None,
                no_second_user=True,
            )
        )
        self.assertEqual(2, Product_Member.objects.get(product_id=1, user=user).role)
        self.assertEqual(
            Product_Invitation_Status.INVITATION_STATUS_ACCEPTED,
            Product_Invitation.objects.filter(product_id=1).latest("id").status,
        )
        self.assertEqual(1, mock_send_email.call_count)
        self.assertEqual("email/product_member.tpl", mock_send_email.call_args[0][2])

    @patch("application.notifications.services.send_notifications_product_member.send_email_notification_background")
    def test_resend_expired_invitation(self, mock_send_email):
        invitation = Product_Invitation.objects.create(
            product_id=1,
            email="expired_resend@example.com",
            role=Roles.Reader,
            invited_by_id=2,
            expires_at=timezone.now() - timedelta(hours=1),
        )

        self._test_api(
            APITest(
                "db_internal_write",
                "patch",
                f"/api/product_invitations/{invitation.pk}/resend/",
                None,
                400,
                "{'message': 'The invitation has expired, invite the user again'}",
                no_second_user=True,
            )
        )
        mock_send_email.assert_not_called()
