from datetime import timedelta
from unittest.mock import patch

from django.utils import timezone

from application.access_control.models import (
    Authorization_Group,
    Authorization_Group_Member,
    User,
)
from application.authorization.services.roles_permissions import Roles
from application.core.models import (
    Product,
    Product_Authorization_Group_Member,
    Product_Invitation,
    Product_Member,
)
from application.core.queries.product_invitation import get_product_invitations
from unittests.base_test_case import BaseTestCase


class TestGetProductInvitations(BaseTestCase):
    @patch("application.core.queries.product_invitation.get_current_user")
    def test_only_maintainer_and_owner_see_invitations(self, mock_current_user):
        product_group = Product.objects.create(name="invitation_query_group", is_product_group=True)
        product = Product.objects.create(name="invitation_query_product", product_group=product_group)
        invitation = Product_Invitation.objects.create(
            product=product,
            email="invitee@example.com",
            role=Roles.Reader,
            expires_at=timezone.now() + timedelta(days=7),
        )

        group_maintainer = User.objects.create(username="invitation_group_maintainer")
        Product_Member.objects.create(product=product_group, user=group_maintainer, role=Roles.Maintainer)

        authorization_group_owner = User.objects.create(username="invitation_authorization_group_owner")
        authorization_group = Authorization_Group.objects.create(name="invitation_authorization_group")
        Authorization_Group_Member.objects.create(
            authorization_group=authorization_group, user=authorization_group_owner
        )
        Product_Authorization_Group_Member.objects.create(
            product=product, authorization_group=authorization_group, role=Roles.Owner
        )

        writer = User.objects.create(username="invitation_writer")
        Product_Member.objects.create(product=product, user=writer, role=Roles.Writer)

        instance_reader = User.objects.create(username="invitation_instance_reader", instance_role=Roles.Reader)

        for user, expected in [
            (group_maintainer, [invitation]),
            (authorization_group_owner, [invitation]),
            (writer, []),
            (instance_reader, []),
        ]:
            mock_current_user.return_value = user
            self.assertEqual(expected, list(get_product_invitations()), user.username)
