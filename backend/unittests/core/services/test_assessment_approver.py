from unittest.mock import patch

from application.access_control.models import Authorization_Group, User
from application.authorization.services.roles_permissions import Roles
from application.core.models import (
    Product,
    Product_Authorization_Group_Member,
    Product_Member,
)
from application.core.services.assessment_approver import (
    _get_highest_user_role,
    sync_designated_approver_memberships,
)
from unittests.base_test_case import BaseTestCase

MODULE = "application.core.services.assessment_approver"


class TestAssessmentApprover(BaseTestCase):
    @patch(f"{MODULE}.get_highest_role_of_product_authorization_group_members_for_user")
    @patch(f"{MODULE}.get_product_member")
    def test_get_highest_user_role_counts_instance_role(self, mock_member, mock_group_role):
        mock_group_role.return_value = 0
        user = User(id=2, username="sa", is_service_account=True, instance_role=Roles.Maintainer)

        mock_member.return_value = None
        self.assertEqual(Roles.Maintainer, _get_highest_user_role(self.product_1, user))

        mock_member.return_value = Product_Member(role=Roles.Owner)
        self.assertEqual(Roles.Owner, _get_highest_user_role(self.product_1, user))


class SyncDesignatedApproverMembershipsTestCase(BaseTestCase):
    def test_sync_adds_writer_membership_for_designated_user(self):
        user = User.objects.create(username="designated_user@example.com")
        product = Product.objects.create(name="product_designated_user")
        product.assessment_approvers.add(user)

        sync_designated_approver_memberships(product)

        product_member = Product_Member.objects.get(product=product, user=user)
        self.assertEqual(Roles.Writer, product_member.role)
        self.assertEqual(1, Product_Member.objects.filter(product=product, user=user).count())

    def test_sync_adds_writer_membership_for_designated_group(self):
        authorization_group = Authorization_Group.objects.create(name="designated_approver_group")
        product = Product.objects.create(name="product_designated_group")
        product.assessment_approver_authorization_groups.add(authorization_group)

        sync_designated_approver_memberships(product)

        product_authorization_group_member = Product_Authorization_Group_Member.objects.get(
            product=product, authorization_group=authorization_group
        )
        self.assertEqual(Roles.Writer, product_authorization_group_member.role)
        self.assertEqual(
            1,
            Product_Authorization_Group_Member.objects.filter(
                product=product, authorization_group=authorization_group
            ).count(),
        )

    def test_sync_idempotent(self):
        user = User.objects.create(username="idempotent_user@example.com")
        authorization_group = Authorization_Group.objects.create(name="idempotent_approver_group")
        product = Product.objects.create(name="product_idempotent")
        product.assessment_approvers.add(user)
        product.assessment_approver_authorization_groups.add(authorization_group)

        sync_designated_approver_memberships(product)
        sync_designated_approver_memberships(product)

        self.assertEqual(1, Product_Member.objects.filter(product=product, user=user).count())
        self.assertEqual(
            1,
            Product_Authorization_Group_Member.objects.filter(
                product=product, authorization_group=authorization_group
            ).count(),
        )

    def test_sync_keeps_existing_role(self):
        user = User.objects.create(username="owner_user@example.com")
        product = Product.objects.create(name="product_existing_owner")
        Product_Member.objects.create(product=product, user=user, role=Roles.Owner)
        product.assessment_approvers.add(user)

        sync_designated_approver_memberships(product)

        product_member = Product_Member.objects.get(product=product, user=user)
        self.assertEqual(Roles.Owner, product_member.role)
        self.assertEqual(1, Product_Member.objects.filter(product=product, user=user).count())

    def test_membership_kept_after_designation_removed(self):
        user = User.objects.create(username="removed_designation_user@example.com")
        product = Product.objects.create(name="product_removed_designation")
        product.assessment_approvers.add(user)

        sync_designated_approver_memberships(product)

        product.assessment_approvers.remove(user)
        sync_designated_approver_memberships(product)

        self.assertTrue(Product_Member.objects.filter(product=product, user=user).exists())
        product_member = Product_Member.objects.get(product=product, user=user)
        self.assertEqual(Roles.Writer, product_member.role)
