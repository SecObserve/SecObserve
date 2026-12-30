from datetime import timedelta
from unittest.mock import Mock, call, patch

from django.utils import timezone
from rest_framework.serializers import ValidationError

from application.access_control.models import Authorization_Group, User
from application.authorization.services.roles_permissions import Permissions, Roles
from application.commons.models import Settings
from application.core.api.serializers_observation import (
    ObservationBulkMarkDuplicatesSerializer,
    ObservationCreateSerializer,
    ObservationLogApprovalBaseSerializer,
    ObservationLogApprovalSerializer,
    ObservationLogBulkApprovalSerializer,
    ObservationUpdateSerializer,
    _get_origin_cloud_resource_url,
)
from application.core.api.serializers_others import BranchSerializer, ServiceSerializer
from application.core.api.serializers_product import (
    NestedProductListSerializer,
    NestedProductSerializer,
    ProductAuthorizationGroupMemberSerializer,
    ProductGroupListSerializer,
    ProductGroupSerializer,
    ProductListSerializer,
    ProductMemberSerializer,
    ProductSerializer,
)
from application.core.models import (
    Branch,
    Observation,
    Observation_Log,
    Product,
    Product_Authorization_Group_Member,
    Service,
)
from application.core.types import Assessment_Status, Severity, Status
from application.import_observations.models import Parser
from application.import_observations.types import Parser_Source, Parser_Type
from application.licenses.models import License_Policy
from application.notifications.types import Webhook_Event_Type
from unittests.base_test_case import BaseTestCase


class TestProductSerializer(BaseTestCase):
    SECRETS = {
        "issue_tracker_api_key": "secret-token",
        "notification_ms_teams_webhook": "https://msteams.example.com/secret",
        "notification_slack_webhook": "https://slack.example.com/secret",
    }

    def _set_secrets(self, product):
        for field, value in self.SECRETS.items():
            setattr(product, field, value)
        product.repository_default_branch = None
        product.save()

    @patch("application.core.api.serializers_product.user_has_permission")
    def test_secrets_hidden_without_edit(self, mock_permissions):
        self._set_secrets(self.product_1)

        mock_permissions.return_value = False
        for serializer in (
            ProductSerializer,
            ProductListSerializer,
            ProductGroupSerializer,
            ProductGroupListSerializer,
        ):
            with self.subTest(serializer=serializer.__name__):
                self.assertFalse(self.SECRETS.keys() & serializer(self.product_1).data.keys())

        mock_permissions.return_value = True
        data = ProductSerializer(self.product_1).data
        self.assertEqual(self.SECRETS, {field: data[field] for field in self.SECRETS})
        data = ProductGroupSerializer(self.product_1).data
        self.assertEqual("https://msteams.example.com/secret", data["notification_ms_teams_webhook"])
        self.assertEqual("https://slack.example.com/secret", data["notification_slack_webhook"])

        for permission_call in mock_permissions.call_args_list:
            self.assertEqual(call(self.product_1, Permissions.Product_Edit), permission_call)

    @patch("application.core.api.serializers_product.get_product_permissions_for_user")
    def test_secrets_hidden_in_nested_serializers(self, mock_permissions):
        mock_permissions.return_value = {Permissions.Product_View, Permissions.Product_Edit}
        self._set_secrets(self.product_1)

        for serializer in (NestedProductSerializer, NestedProductListSerializer):
            with self.subTest(serializer=serializer.__name__):
                self.assertFalse(self.SECRETS.keys() & serializer(self.product_1).data.keys())

    @patch("application.core.api.serializers_product.user_has_permission")
    def test_update_keeps_change_timestamps(self, mock_permissions):
        mock_permissions.return_value = True
        self.product_1.repository_default_branch = None
        self.product_1.save()
        last_observation_change = self.product_1.last_observation_change
        last_license_change = self.product_1.last_license_change

        # The UI sends back the values it has loaded, which may be older than the current ones
        serializer = ProductSerializer(
            self.product_1,
            data={"last_observation_change": "2020-01-01T00:00:00Z", "last_license_change": "2020-01-01T00:00:00Z"},
            partial=True,
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()

        self.product_1.refresh_from_db()
        self.assertEqual(last_observation_change, self.product_1.last_observation_change)
        self.assertEqual(last_license_change, self.product_1.last_license_change)


class TestBranchSerializerSecurityGate(BaseTestCase):
    def _annotate(self, branch, critical=0):
        branch.active_critical_observation_count = critical
        branch.active_high_observation_count = 0
        branch.active_medium_observation_count = 0
        branch.active_low_observation_count = 0
        branch.active_none_observation_count = 0
        branch.active_unknown_observation_count = 0

    def test_security_gate_passed(self):
        self.product_1.security_gate_active = True
        self.product_1.security_gate_threshold_critical = 1
        self._annotate(self.branch_1, critical=1)

        self.assertTrue(BranchSerializer().get_security_gate_passed(self.branch_1))

    def test_security_gate_failed(self):
        self.product_1.security_gate_active = True
        self.product_1.security_gate_threshold_critical = 1
        self._annotate(self.branch_1, critical=2)

        self.assertFalse(BranchSerializer().get_security_gate_passed(self.branch_1))

    def test_security_gate_disabled(self):
        self.product_1.security_gate_active = False
        self._annotate(self.branch_1, critical=2)

        self.assertIsNone(BranchSerializer().get_security_gate_passed(self.branch_1))

    def test_security_gate_without_annotations(self):
        self.product_1.security_gate_active = True

        self.assertIsNone(BranchSerializer().get_security_gate_passed(self.branch_1))

    @patch("application.core.services.security_gate.get_priority_counts", return_value={1: 1})
    def test_security_gate_failed_on_priority(self, get_priority_counts_mock):
        self.product_1.security_gate_active = True
        self.product_1.security_gate_priority_thresholds = [{"priority": 1, "threshold": 0}]
        self._annotate(self.branch_1)

        self.assertFalse(BranchSerializer().get_security_gate_passed(self.branch_1))
        get_priority_counts_mock.assert_called_once_with(self.branch_1)


class TestBranchSerializer(BaseTestCase):
    @patch("application.core.api.serializers_product.is_user_designated_assessment_approver")
    @patch("application.core.api.serializers_product.assessment_approvers_configured")
    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    @patch("application.core.api.serializers_product.get_permissions_for_role")
    def test_get_permissions_user(
        self, mock_permissions, mock_highest_user_role, mock_user, mock_configured, mock_approver
    ):
        mock_permissions.return_value = [Permissions.Product_View]
        mock_highest_user_role.return_value = Roles.Writer
        mock_user.return_value = self.user_internal
        mock_configured.return_value = False
        product_serializer = ProductSerializer()
        self.assertEqual(
            [Permissions.Product_View],
            product_serializer.get_permissions(obj=self.product_1),
        )
        mock_highest_user_role.assert_called_with(self.product_1)
        mock_permissions.assert_called_with(Roles.Writer)

    @patch("application.core.api.serializers_product.is_user_designated_assessment_approver")
    @patch("application.core.api.serializers_product.assessment_approvers_configured")
    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    @patch("application.core.api.serializers_product.get_permissions_for_role")
    def test_get_permissions_approval_kept_without_designated_approvers(
        self, mock_permissions, mock_highest_user_role, mock_user, mock_configured, mock_approver
    ):
        mock_permissions.return_value = {Permissions.Observation_View, Permissions.Observation_Log_Approval}
        mock_highest_user_role.return_value = Roles.Writer
        mock_user.return_value = self.user_internal
        mock_configured.return_value = False
        product_serializer = ProductSerializer()
        self.assertEqual(
            {Permissions.Observation_View, Permissions.Observation_Log_Approval},
            product_serializer.get_permissions(obj=self.product_1),
        )
        mock_approver.assert_not_called()

    @patch("application.core.api.serializers_product.is_user_designated_assessment_approver")
    @patch("application.core.api.serializers_product.assessment_approvers_configured")
    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    @patch("application.core.api.serializers_product.get_permissions_for_role")
    def test_get_permissions_approval_kept_for_designated_approver(
        self, mock_permissions, mock_highest_user_role, mock_user, mock_configured, mock_approver
    ):
        mock_permissions.return_value = {Permissions.Observation_View, Permissions.Observation_Log_Approval}
        mock_highest_user_role.return_value = Roles.Writer
        mock_user.return_value = self.user_internal
        mock_configured.return_value = True
        mock_approver.return_value = True
        product_serializer = ProductSerializer()
        self.assertEqual(
            {Permissions.Observation_View, Permissions.Observation_Log_Approval},
            product_serializer.get_permissions(obj=self.product_1),
        )

    @patch("application.core.api.serializers_product.is_user_designated_assessment_approver")
    @patch("application.core.api.serializers_product.assessment_approvers_configured")
    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    @patch("application.core.api.serializers_product.get_permissions_for_role")
    def test_get_permissions_approval_stripped_for_non_designated(
        self, mock_permissions, mock_highest_user_role, mock_user, mock_configured, mock_approver
    ):
        mock_permissions.return_value = {Permissions.Observation_View, Permissions.Observation_Log_Approval}
        mock_highest_user_role.return_value = Roles.Writer
        mock_user.return_value = self.user_internal
        mock_configured.return_value = True
        mock_approver.return_value = False
        product_serializer = ProductSerializer()
        self.assertEqual(
            {Permissions.Observation_View},
            product_serializer.get_permissions(obj=self.product_1),
        )

    @patch("application.core.api.serializers_product.is_user_designated_assessment_approver")
    @patch("application.core.api.serializers_product.assessment_approvers_configured")
    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    @patch("application.core.api.serializers_product.get_permissions_for_role")
    def test_get_permissions_approval_kept_for_non_designated_owner(
        self, mock_permissions, mock_highest_user_role, mock_user, mock_configured, mock_approver
    ):
        mock_permissions.return_value = {Permissions.Observation_View, Permissions.Observation_Log_Approval}
        mock_highest_user_role.return_value = Roles.Owner
        mock_user.return_value = self.user_internal
        mock_configured.return_value = True
        mock_approver.return_value = False
        product_serializer = ProductSerializer()
        self.assertEqual(
            {Permissions.Observation_View, Permissions.Observation_Log_Approval},
            product_serializer.get_permissions(obj=self.product_1),
        )

    def test_validate_rejects_reader_designated_approver_group(self):
        product = Product.objects.create(name="product")
        authorization_group = Authorization_Group.objects.create(name="reader_approver_group")
        Product_Authorization_Group_Member.objects.create(
            product=product, authorization_group=authorization_group, role=Roles.Reader
        )
        product_serializer = ProductSerializer(product)

        with self.assertRaises(ValidationError):
            product_serializer.validate({"assessment_approver_authorization_groups": [authorization_group]})

    def test_validate_allows_writer_designated_approver_group(self):
        product = Product.objects.create(name="product")
        authorization_group = Authorization_Group.objects.create(name="writer_approver_group")
        Product_Authorization_Group_Member.objects.create(
            product=product, authorization_group=authorization_group, role=Roles.Writer
        )
        product_serializer = ProductSerializer(product)
        attrs = {"assessment_approver_authorization_groups": [authorization_group]}

        self.assertEqual(attrs, product_serializer.validate(attrs))

    @patch("application.core.api.serializers_product.get_product_member")
    def test_validate_security_gate_active_empty(self, mock_product_member):
        product = Product()
        product.security_gate_active = True
        product.security_gate_threshold_critical = None
        product.security_gate_threshold_high = None
        product.security_gate_threshold_medium = None
        product.security_gate_threshold_low = None
        product.security_gate_threshold_none = None
        product.security_gate_threshold_unknown = None
        product.save()

        product_serializer = ProductSerializer(product)
        data = product_serializer.validate(product_serializer.data)

        settings = Settings.load()
        self.assertEqual(settings.security_gate_threshold_critical, data["security_gate_threshold_critical"])
        self.assertEqual(settings.security_gate_threshold_high, data["security_gate_threshold_high"])
        self.assertEqual(settings.security_gate_threshold_medium, data["security_gate_threshold_medium"])
        self.assertEqual(settings.security_gate_threshold_low, data["security_gate_threshold_low"])
        self.assertEqual(settings.security_gate_threshold_none, data["security_gate_threshold_none"])
        self.assertEqual(settings.security_gate_threshold_unknown, data["security_gate_threshold_unknown"])

    @patch("application.core.api.serializers_product.get_product_member")
    def test_validate_security_gate_active_full(self, mock_product_member):
        product = Product()
        product.security_gate_active = True
        product.security_gate_threshold_critical = 1
        product.security_gate_threshold_high = 2
        product.security_gate_threshold_medium = 3
        product.security_gate_threshold_low = 4
        product.security_gate_threshold_none = 5
        product.security_gate_threshold_unknown = 6
        product.save()

        product_serializer = ProductSerializer(product)
        data = product_serializer.validate(product_serializer.data)

        self.assertEqual(1, data["security_gate_threshold_critical"])
        self.assertEqual(2, data["security_gate_threshold_high"])
        self.assertEqual(3, data["security_gate_threshold_medium"])
        self.assertEqual(4, data["security_gate_threshold_low"])
        self.assertEqual(5, data["security_gate_threshold_none"])
        self.assertEqual(6, data["security_gate_threshold_unknown"])

    @patch("application.core.api.serializers_product.get_product_member")
    def test_validate_security_gate_active_zero(self, mock_product_member):
        """Zero is the strictest threshold, it must not be replaced by the default of the settings."""
        product = Product()
        product.security_gate_active = True
        product.security_gate_threshold_critical = 0
        product.security_gate_threshold_high = 0
        product.security_gate_threshold_medium = 0
        product.security_gate_threshold_low = 0
        product.security_gate_threshold_none = 0
        product.security_gate_threshold_unknown = 0
        product.save()

        product_serializer = ProductSerializer(product)
        data = product_serializer.validate(product_serializer.data)

        self.assertEqual(0, data["security_gate_threshold_critical"])
        self.assertEqual(0, data["security_gate_threshold_high"])
        self.assertEqual(0, data["security_gate_threshold_medium"])
        self.assertEqual(0, data["security_gate_threshold_low"])
        self.assertEqual(0, data["security_gate_threshold_none"])
        self.assertEqual(0, data["security_gate_threshold_unknown"])

    @patch("application.core.api.serializers_product.get_product_member")
    def test_validate_security_gate_active_copies_priority_thresholds(self, mock_product_member):
        settings = Settings.load()
        settings.security_gate_priority_thresholds = [{"priority": 1, "threshold": 0}]
        settings.save()
        data = ProductSerializer().validate({"security_gate_active": True})
        self.assertEqual(data["security_gate_priority_thresholds"], [{"priority": 1, "threshold": 0}])
        self.assertIsNot(data["security_gate_priority_thresholds"], settings.security_gate_priority_thresholds)

    def test_validate_security_gate_inactive_clears_priority_thresholds(self):
        data = ProductSerializer().validate(
            {"security_gate_active": False, "security_gate_priority_thresholds": [{"priority": 1, "threshold": 0}]}
        )
        self.assertIsNone(data["security_gate_priority_thresholds"])

    def test_validate_priority_thresholds_rejects_invalid(self):
        with self.assertRaisesRegex(ValidationError, "Priority 1 is listed twice"):
            ProductSerializer().validate(
                {
                    "security_gate_active": True,
                    "security_gate_priority_thresholds": [
                        {"priority": 1, "threshold": 0},
                        {"priority": 1, "threshold": 1},
                    ],
                }
            )

    def test_validate_priority_thresholds_sorted_and_partial_update_keeps_stored(self):
        data = ProductSerializer().validate(
            {
                "security_gate_active": True,
                "security_gate_priority_thresholds": [
                    {"priority": 2, "threshold": 1},
                    {"priority": 1, "threshold": 0},
                ],
            }
        )
        self.assertEqual([pair["priority"] for pair in data["security_gate_priority_thresholds"]], [1, 2])

        self.product_1.security_gate_active = True
        self.product_1.security_gate_priority_thresholds = [{"priority": 1, "threshold": 0}]
        data = ProductSerializer(self.product_1, partial=True).validate({"name": "renamed"})
        self.assertNotIn("security_gate_priority_thresholds", data)

    def test_validate_repository_prefix_empty(self):
        product = Product()
        product.name = "Test Product"
        product.repository_prefix = ""
        product.save()

        product_serializer = ProductSerializer(product)
        validated_data = product_serializer.run_validation(product_serializer.data)

        self.assertEqual("", validated_data["repository_prefix"])

    def test_validate_repository_prefix_invalid(self):
        product = Product()
        product.name = "Test Product"
        product.repository_prefix = "invalid_url"
        product.save()

        product_serializer = ProductSerializer(product)
        with self.assertRaises(ValidationError) as e:
            product_serializer.run_validation(product_serializer.data)

        self.assertEqual(
            "{'repository_prefix': [ErrorDetail(string='Not a valid URL', code='invalid')]}",
            str(e.exception),
        )

    def test_validate_repository_prefix_valid(self):
        product = Product()
        product.name = "Test Product"
        product.repository_prefix = "https://example.com"
        product.save()

        product_serializer = ProductSerializer(product)
        validated_data = product_serializer.run_validation(product_serializer.data)

        self.assertEqual("https://example.com", validated_data["repository_prefix"])

    @patch("application.core.api.serializers_product.user_has_permission")
    def test_validate_notification_msteams_slack_invalid(self, mock_permissions):
        mock_permissions.return_value = True
        product = Product()
        product.name = "Test Product"
        product.notification_ms_teams_webhook = "invalid_url"
        product.notification_slack_webhook = "invalid_url"
        product.save()

        product_serializer = ProductSerializer(product)
        with self.assertRaises(ValidationError) as e:
            product_serializer.run_validation(product_serializer.data)

        self.assertEqual(
            "{'notification_ms_teams_webhook': [ErrorDetail(string='Not a valid URL', code='invalid')], 'notification_slack_webhook': [ErrorDetail(string='Not a valid URL', code='invalid')]}",
            str(e.exception),
        )


class TestProductMemberSerializer(BaseTestCase):
    def test_validate_product_change(self):
        product_2 = Product(name="product_2")
        product_member_serializer = ProductMemberSerializer(self.product_member_1)
        attrs = {
            "product": product_2,
        }

        with self.assertRaises(ValidationError) as e:
            product_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='Product and user cannot be changed', code='invalid')]",
            str(e.exception),
        )

    def test_validate_user_change(self):
        product_member_serializer = ProductMemberSerializer(self.product_member_1)
        attrs = {
            "user": self.user_external,
        }

        with self.assertRaises(ValidationError) as e:
            product_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='Product and user cannot be changed', code='invalid')]",
            str(e.exception),
        )

    @patch("application.core.api.serializers_product.get_product_member")
    def test_validate_already_exists(self, mock_product_member):
        mock_product_member.return_value = self.product_member_1
        product_member_serializer = ProductMemberSerializer()
        attrs = {
            "product": self.product_1,
            "user": self.user_internal,
        }

        with self.assertRaises(ValidationError) as e:
            product_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='Product member product_1 / user_internal@example.com already exists', code='invalid')]",
            str(e.exception),
        )
        mock_product_member.assert_called_with(self.product_1, self.user_internal)

    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    def test_validate_add_owner_not_permitted(self, mock_highest_user_role, mock_user):
        mock_highest_user_role.return_value = Roles.Maintainer
        mock_user.return_value = self.user_external
        product_member_serializer = ProductMemberSerializer(self.product_member_1)
        attrs = {"role": Roles.Owner}

        with self.assertRaises(ValidationError) as e:
            product_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='You are not permitted to add a member as Owner', code='invalid')]",
            str(e.exception),
        )
        mock_highest_user_role.assert_called_with(self.product_1, self.user_external)
        mock_user.assert_called_once()

    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    def test_validate_change_owner_not_permitted(self, mock_highest_user_role, mock_user):
        mock_highest_user_role.return_value = Roles.Maintainer
        mock_user.return_value = self.user_external
        self.product_member_1.role = Roles.Owner
        product_member_serializer = ProductMemberSerializer(self.product_member_1)
        attrs = {"role": Roles.Writer}

        with self.assertRaises(ValidationError) as e:
            product_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='You are not permitted to change the Owner role', code='invalid')]",
            str(e.exception),
        )
        mock_highest_user_role.assert_called_with(self.product_1, self.user_external)
        mock_user.assert_called_once()

    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    def test_validate_successful_with_instance(self, mock_highest_user_role, mock_user):
        mock_highest_user_role.return_value = Roles.Maintainer
        mock_user.return_value = self.user_internal
        product_member_serializer = ProductMemberSerializer(self.product_member_1)
        attrs = {"role": Roles.Writer}

        new_attrs = product_member_serializer.validate(attrs)

        self.assertEqual(new_attrs, attrs)
        mock_highest_user_role.assert_called_with(self.product_1, self.user_internal)
        mock_user.assert_called_once()

    @patch("application.core.api.serializers_product.get_product_member")
    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    def test_validate_successful_no_instance(self, mock_highest_user_role, mock_user, mock_product_member):
        mock_product_member.return_value = None
        mock_highest_user_role.return_value = Roles.Maintainer
        mock_user.return_value = self.user_internal
        product_member_serializer = ProductMemberSerializer()
        attrs = {
            "product": self.product_1,
            "user": self.user_external,
            "role": Roles.Writer,
        }

        new_attrs = product_member_serializer.validate(attrs)

        self.assertEqual(new_attrs, attrs)
        mock_product_member.assert_called_with(self.product_1, self.user_external)
        mock_highest_user_role.assert_called_with(self.product_1, self.user_internal)
        mock_user.assert_called_once()


class TestProductAuthorizationGroupMemberSerializer(BaseTestCase):
    def test_validate_product_change(self):
        product_2 = Product(name="product_2")
        product_authorization_group_member_serializer = ProductAuthorizationGroupMemberSerializer(
            self.product_authorization_group_member_1
        )
        attrs = {
            "product": product_2,
        }

        with self.assertRaises(ValidationError) as e:
            product_authorization_group_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='Product and authorization group cannot be changed', code='invalid')]",
            str(e.exception),
        )

    def test_validate_authorization_group_change(self):
        authorization_group_1 = Authorization_Group(name="authorization_group_2")
        product_authorization_group_member_serializer = ProductAuthorizationGroupMemberSerializer(
            self.product_authorization_group_member_1
        )
        attrs = {
            "authorization_group": authorization_group_1,
        }

        with self.assertRaises(ValidationError) as e:
            product_authorization_group_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='Product and authorization group cannot be changed', code='invalid')]",
            str(e.exception),
        )

    @patch("application.core.api.serializers_product.get_product_authorization_group_member")
    def test_validate_already_exists(self, mock_product_authorization_group_member):
        mock_product_authorization_group_member.return_value = self.product_authorization_group_member_1
        product_authorization_group_member_serializer = ProductAuthorizationGroupMemberSerializer()
        attrs = {
            "product": self.product_1,
            "authorization_group": self.authorization_group_1,
        }

        with self.assertRaises(ValidationError) as e:
            product_authorization_group_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='Product authorization group member product_1 / authorization_group_1 already exists', code='invalid')]",
            str(e.exception),
        )
        mock_product_authorization_group_member.assert_called_with(self.product_1, self.authorization_group_1)

    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    def test_validate_add_owner_not_permitted(self, mock_highest_user_role, mock_user):
        mock_highest_user_role.return_value = Roles.Maintainer
        mock_user.return_value = self.user_external
        product_authorization_group_member_serializer = ProductAuthorizationGroupMemberSerializer(
            self.product_authorization_group_member_1
        )
        attrs = {"role": Roles.Owner}

        with self.assertRaises(ValidationError) as e:
            product_authorization_group_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='You are not permitted to add a member as Owner', code='invalid')]",
            str(e.exception),
        )
        mock_highest_user_role.assert_called_with(self.product_1, self.user_external)
        mock_user.assert_called_once()

    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    def test_validate_change_owner_not_permitted(self, mock_highest_user_role, mock_user):
        mock_highest_user_role.return_value = Roles.Maintainer
        mock_user.return_value = self.user_external
        self.product_authorization_group_member_1.role = Roles.Owner
        product_authorization_group_member_serializer = ProductAuthorizationGroupMemberSerializer(
            self.product_authorization_group_member_1
        )
        attrs = {"role": Roles.Writer}

        with self.assertRaises(ValidationError) as e:
            product_authorization_group_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='You are not permitted to change the Owner role', code='invalid')]",
            str(e.exception),
        )
        mock_highest_user_role.assert_called_with(self.product_1, self.user_external)
        mock_user.assert_called_once()

    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    def test_validate_successful_with_instance(self, mock_highest_user_role, mock_user):
        mock_highest_user_role.return_value = Roles.Maintainer
        mock_user.return_value = self.user_internal
        product_authorization_group_member_serializer = ProductAuthorizationGroupMemberSerializer(
            self.product_authorization_group_member_1
        )
        attrs = {"role": Roles.Writer}

        new_attrs = product_authorization_group_member_serializer.validate(attrs)

        self.assertEqual(new_attrs, attrs)
        mock_highest_user_role.assert_called_with(self.product_1, self.user_internal)
        mock_user.assert_called_once()

    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    def test_validate_reader_role_rejected_for_designated_approver_group(self, mock_highest_user_role, mock_user):
        mock_highest_user_role.return_value = Roles.Owner
        mock_user.return_value = self.user_internal
        product = Product.objects.create(name="product")
        authorization_group = Authorization_Group.objects.create(name="designated_approver_group")
        product_authorization_group_member = Product_Authorization_Group_Member.objects.create(
            product=product, authorization_group=authorization_group, role=Roles.Writer
        )
        product.assessment_approver_authorization_groups.add(authorization_group)
        product_authorization_group_member_serializer = ProductAuthorizationGroupMemberSerializer(
            product_authorization_group_member
        )
        attrs = {"role": Roles.Reader}

        with self.assertRaises(ValidationError) as e:
            product_authorization_group_member_serializer.validate(attrs)

        self.assertEqual(
            "[ErrorDetail(string='Designated approver groups must have at least the Writer role.', code='invalid')]",
            str(e.exception),
        )
        mock_highest_user_role.assert_called_with(product, self.user_internal)
        mock_user.assert_called_once()

    @patch("application.core.api.serializers_product.get_product_authorization_group_member")
    @patch("application.core.api.serializers_product.get_current_user")
    @patch("application.core.api.serializers_product.get_highest_user_role")
    def test_validate_successful_no_instance(
        self, mock_highest_user_role, mock_user, mock_product_authorization_group_member
    ):
        mock_product_authorization_group_member.return_value = None
        mock_highest_user_role.return_value = Roles.Maintainer
        mock_user.return_value = self.user_internal
        product_authorization_group_member_serializer = ProductAuthorizationGroupMemberSerializer()
        attrs = {
            "product": self.product_1,
            "authorization_group": self.authorization_group_1,
            "role": Roles.Writer,
        }

        new_attrs = product_authorization_group_member_serializer.validate(attrs)

        self.assertEqual(new_attrs, attrs)
        mock_product_authorization_group_member.assert_called_with(self.product_1, self.authorization_group_1)
        mock_highest_user_role.assert_called_with(self.product_1, self.user_internal)
        mock_user.assert_called_once()


class TestObservationSerializer(BaseTestCase):
    def test_github_repository_url_generation(self):
        """Test that GitHub repository URLs are generated correctly"""
        observation = Mock(spec=Observation)
        observation.origin_cloud_provider = "github"
        observation.origin_cloud_account_subscription_project = "owner/repo"
        observation.origin_cloud_resource = "my-repo"
        observation.origin_cloud_resource_type = "githubrepository"

        result = _get_origin_cloud_resource_url(observation)
        expected = "https://github.com/owner/repo/my-repo"
        self.assertEqual(result, expected)

    def test_github_organization_url_generation(self):
        """Test that GitHub organization URLs are generated correctly"""
        observation = Mock(spec=Observation)
        observation.origin_cloud_provider = "github"
        observation.origin_cloud_account_subscription_project = "owner/repo"
        observation.origin_cloud_resource = "my-org"
        observation.origin_cloud_resource_type = "githuborganization"

        result = _get_origin_cloud_resource_url(observation)
        expected = "https://github.com/my-org"
        self.assertEqual(result, expected)

    def test_case_insensitive_provider(self):
        """Test that provider name is case insensitive"""
        observation = Mock(spec=Observation)
        observation.origin_cloud_provider = "GITHUB"
        observation.origin_cloud_account_subscription_project = "owner/repo"
        observation.origin_cloud_resource = "my-repo"
        observation.origin_cloud_resource_type = "githubrepository"

        result = _get_origin_cloud_resource_url(observation)
        expected = "https://github.com/owner/repo/my-repo"
        self.assertEqual(result, expected)

    def test_case_insensitive_resource_type(self):
        """Test that resource type is case insensitive"""
        observation = Mock(spec=Observation)
        observation.origin_cloud_provider = "github"
        observation.origin_cloud_account_subscription_project = "owner/repo"
        observation.origin_cloud_resource = "my-repo"
        observation.origin_cloud_resource_type = "GITHUBREPOSITORY"

        result = _get_origin_cloud_resource_url(observation)
        expected = "https://github.com/owner/repo/my-repo"
        self.assertEqual(result, expected)

    def test_non_github_provider_returns_none(self):
        """Test that non-GitHub providers return None"""
        observation = Mock(spec=Observation)
        observation.origin_cloud_provider = "aws"
        observation.origin_cloud_account_subscription_project = "account"
        observation.origin_cloud_resource = "resource"
        observation.origin_cloud_resource_type = "githubrepository"

        result = _get_origin_cloud_resource_url(observation)
        self.assertIsNone(result)

    def test_missing_account_subscription_project_returns_none(self):
        """Test that missing account/subscription/project returns None"""
        observation = Mock(spec=Observation)
        observation.origin_cloud_provider = "github"
        observation.origin_cloud_account_subscription_project = None
        observation.origin_cloud_resource = "resource"
        observation.origin_cloud_resource_type = "githubrepository"

        result = _get_origin_cloud_resource_url(observation)
        self.assertIsNone(result)

    def test_missing_resource_returns_none(self):
        """Test that missing resource returns None"""
        observation = Mock(spec=Observation)
        observation.origin_cloud_provider = "github"
        observation.origin_cloud_account_subscription_project = "account"
        observation.origin_cloud_resource = None
        observation.origin_cloud_resource_type = "githubrepository"

        result = _get_origin_cloud_resource_url(observation)
        self.assertIsNone(result)

    def test_unsupported_resource_type_returns_none(self):
        """Test that unsupported resource types return None"""
        observation = Mock(spec=Observation)
        observation.origin_cloud_provider = "github"
        observation.origin_cloud_account_subscription_project = "account"
        observation.origin_cloud_resource = "resource"
        observation.origin_cloud_resource_type = "unsupportedtype"

        result = _get_origin_cloud_resource_url(observation)
        self.assertIsNone(result)

    def test_empty_strings_returns_none(self):
        """Test that empty strings return None"""
        observation = Mock(spec=Observation)
        observation.origin_cloud_provider = ""
        observation.origin_cloud_account_subscription_project = ""
        observation.origin_cloud_resource = ""
        observation.origin_cloud_resource_type = ""

        result = _get_origin_cloud_resource_url(observation)
        self.assertIsNone(result)


class TestObservationLogApprovalSerializer(BaseTestCase):
    """Tests for the validate method of ObservationLogApprovalSerializer"""

    def _get_serializer_data(self, **kwargs):
        """Helper to create consistent test data with sensible defaults"""
        # Default: Valid Approval
        data = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            "comment": "Test comment",  # Serializer expects 'comment' as required in Meta/fields if needed,
            # but here we focus on the specific validation logic.
            # Note: The serializer definition shows 'comment' is required=True.
        }
        data.update(kwargs)
        return data

    def test_valid_approval_no_remark(self):
        """Test that valid approval without rejection remark passes validation"""
        data = self._get_serializer_data(
            assessment_status=Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            rejection_remark="",  # Empty string is allowed for approvals
            observation_log_comment="",
        )
        serializer = ObservationLogApprovalSerializer(data=data)
        # The 'comment' field is required by the Serializer class definition (comment = CharField(..., required=True))
        # So we must provide it or it will fail earlier.
        # However, looking at the code snippet provided:
        # class ObservationLogApprovalSerializer(Serializer):
        #     ...
        #     comment = CharField(max_length=4096, required=True)
        # So 'comment' is mandatory.

        try:
            if not serializer.is_valid():
                self.fail(f"Validation failed unexpectedly: {serializer.errors}")
        except ValidationError as e:
            self.fail(f"Unexpected ValidationError: {e}")

    def test_valid_approval_with_remark_raises_error(self):
        """Test that providing a rejection remark with an approval raises a validation error"""
        data = self._get_serializer_data(
            assessment_status=Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            rejection_remark="This should fail",  # Non-empty string
        )
        serializer = ObservationLogApprovalSerializer(data=data)

        with self.assertRaises(ValidationError) as context:
            if not serializer.is_valid():
                raise ValidationError(serializer.errors)

        # Check that the error message matches the expected logic
        # Note: DRF validation errors are often raised during is_valid() or explicit raise
        self.assertIn("Remark for rejection cannot be set with approval", str(context.exception))

    def test_valid_rejection_with_remark(self):
        """Test that valid rejection with a remark passes validation"""
        data = self._get_serializer_data(
            assessment_status=Assessment_Status.ASSESSMENT_STATUS_REJECTED,
            rejection_remark="This is invalid",  # Non-empty string required for rejection
            observation_log_comment="",
        )
        serializer = ObservationLogApprovalSerializer(data=data)

        # 'comment' is required by the class definition
        data["comment"] = "Valid comment for rejection"
        serializer = ObservationLogApprovalSerializer(data=data)

        try:
            if not serializer.is_valid():
                self.fail(f"Validation failed unexpectedly: {serializer.errors}")
        except ValidationError as e:
            self.fail(f"Unexpected ValidationError: {e}")

    def test_invalid_rejection_without_remark(self):
        """Test that rejection without a remark raises a validation error"""
        data = self._get_serializer_data(
            assessment_status=Assessment_Status.ASSESSMENT_STATUS_REJECTED,
            rejection_remark="",  # Empty string is not allowed for rejection
        )
        # 'comment' is required by the class definition
        data["comment"] = "Valid comment"

        serializer = ObservationLogApprovalSerializer(data=data)

        with self.assertRaises(ValidationError) as context:
            if not serializer.is_valid():
                raise ValidationError(serializer.errors)

        self.assertIn("Rejection needs a remark", str(context.exception))

    def test_invalid_approval_with_observation_log_comment(self):
        """Test that providing an observation log comment with standard approval raises error"""
        data = self._get_serializer_data(
            assessment_status=Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            observation_log_comment="Some edit comment",  # Should not be allowed for standard approval
        )
        serializer = ObservationLogApprovalSerializer(data=data)

        with self.assertRaises(ValidationError) as context:
            if not serializer.is_valid():
                raise ValidationError(serializer.errors)

        self.assertIn("Comment for observation Log cannot be set with approval", str(context.exception))

    def test_invalid_rejection_with_observation_log_comment(self):
        """Test that providing an observation log comment with rejection raises error"""
        data = self._get_serializer_data(
            assessment_status=Assessment_Status.ASSESSMENT_STATUS_REJECTED,
            rejection_remark="Rejected",
            observation_log_comment="Some edit comment",  # Should not be allowed for rejection
        )
        serializer = ObservationLogApprovalSerializer(data=data)

        with self.assertRaises(ValidationError) as context:
            if not serializer.is_valid():
                raise ValidationError(serializer.errors)

        self.assertIn("Comment for observation Log cannot be set with approval", str(context.exception))

    def test_valid_approval_with_edits_has_comment(self):
        """Test that APPROVED_WITH_EDITS works when comment is present"""
        data = self._get_serializer_data(
            assessment_status=Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
            observation_log_comment="Edits were made",
        )
        serializer = ObservationLogApprovalSerializer(data=data)

        try:
            if not serializer.is_valid():
                self.fail(f"Validation failed unexpectedly: {serializer.errors}")
        except ValidationError as e:
            self.fail(f"Unexpected ValidationError: {e}")

    def test_invalid_approval_with_edits_no_comment(self):
        """Test that APPROVED_WITH_EDITS fails when comment is missing"""
        data = self._get_serializer_data(
            assessment_status=Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
            observation_log_comment="",  # Empty string as per default or omitted
        )
        serializer = ObservationLogApprovalSerializer(data=data)

        with self.assertRaises(ValidationError) as context:
            if not serializer.is_valid():
                raise ValidationError(serializer.errors)

        self.assertIn("Approval with edits needs an observation log comment", str(context.exception))


class TestObservationLogBulkApprovalSerializer(BaseTestCase):
    """Tests for the validate method of ObservationLogBulkApprovalSerializer"""

    def test_approved_with_rejection_remark_raises(self):
        serializer = ObservationLogBulkApprovalSerializer()
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            "rejection_remark": "This should fail",
        }

        with self.assertRaises(ValidationError) as e:
            serializer.validate(attrs)

        self.assertIn("Remark for rejection cannot be set with approval", str(e.exception))

    def test_approved_without_rejection_remark_valid(self):
        serializer = ObservationLogBulkApprovalSerializer()
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            "rejection_remark": "",
        }

        new_attrs = serializer.validate(attrs)

        self.assertEqual(new_attrs, attrs)

    def test_rejected_without_rejection_remark_raises(self):
        serializer = ObservationLogBulkApprovalSerializer()
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_REJECTED,
            "rejection_remark": "",
        }

        with self.assertRaises(ValidationError) as e:
            serializer.validate(attrs)

        self.assertIn("Rejection needs a remark", str(e.exception))

    def test_rejected_with_rejection_remark_valid(self):
        serializer = ObservationLogBulkApprovalSerializer()
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_REJECTED,
            "rejection_remark": "This is invalid",
        }

        new_attrs = serializer.validate(attrs)

        self.assertEqual(new_attrs, attrs)

    def test_no_status_valid(self):
        serializer = ObservationLogBulkApprovalSerializer()
        attrs = {
            "rejection_remark": "",
        }

        new_attrs = serializer.validate(attrs)

        self.assertEqual(new_attrs, attrs)

    def test_approved_with_vex_justification_raises(self):
        serializer = ObservationLogBulkApprovalSerializer()
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            "observation_log_vex_justification": "component_not_present",
        }

        with self.assertRaises(ValidationError) as e:
            serializer.validate(attrs)

        self.assertIn("VEX justification for observation log cannot be set with approval", str(e.exception))

    def test_approved_with_edits_and_vex_valid(self):
        data = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
            "observation_log_comment": "Edited comment",
            "observation_log_vex_justification": "component_not_present",
            "observation_log_vex_remediations": [{"category": "workaround", "text": "Blocked"}],
            "observation_logs": [1, 2],
        }
        serializer = ObservationLogBulkApprovalSerializer(data=data)

        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_approved_with_edits_without_comment_keeps_the_comments(self):
        data = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
            "observation_log_vex_justification": "component_not_present",
            "observation_logs": [1, 2],
        }

        self.assertTrue(ObservationLogBulkApprovalSerializer(data=data).is_valid())

    def test_vex_remediations_are_validated(self):
        for remediations, valid in [("", True), (None, True), ("not a list", False), (["text"], False)]:
            with self.subTest(remediations=remediations):
                data = {
                    "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
                    "observation_log_comment": "Edited comment",
                    "observation_log_vex_remediations": remediations,
                    "observation_logs": [1],
                }
                self.assertEqual(valid, ObservationLogBulkApprovalSerializer(data=data).is_valid())


class TestObservationBulkMarkDuplicatesSerializer(BaseTestCase):
    def test_potential_duplicates_must_not_be_empty(self):
        for potential_duplicates, valid in [([], False), ([1], True)]:
            with self.subTest(potential_duplicates=potential_duplicates):
                data = {"observation_id": 1, "potential_duplicates": potential_duplicates}
                self.assertEqual(valid, ObservationBulkMarkDuplicatesSerializer(data=data).is_valid())


class TestObservationLogApprovalBaseSerializer(BaseTestCase):
    """Tests for the shared _validate_approval method of ObservationLogApprovalBaseSerializer"""

    def setUp(self):
        super().setUp()
        self.serializer = ObservationLogApprovalBaseSerializer()

    def test_approved_with_rejection_remark_raises(self):
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            "rejection_remark": "This should fail",
        }

        with self.assertRaises(ValidationError) as e:
            self.serializer._validate_approval(attrs)

        self.assertIn("Remark for rejection cannot be set with approval", str(e.exception))

    def test_approved_with_edits_with_rejection_remark_raises(self):
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
            "rejection_remark": "This should fail",
            "observation_log_comment": "Edits were made",
        }

        with self.assertRaises(ValidationError) as e:
            self.serializer._validate_approval(attrs)

        self.assertIn("Remark for rejection cannot be set with approval", str(e.exception))

    def test_approved_without_rejection_remark_valid(self):
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            "rejection_remark": "",
        }

        self.assertIsNone(self.serializer._validate_approval(attrs))

    def test_rejected_without_rejection_remark_raises(self):
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_REJECTED,
            "rejection_remark": "",
        }

        with self.assertRaises(ValidationError) as e:
            self.serializer._validate_approval(attrs)

        self.assertIn("Rejection needs a remark", str(e.exception))

    def test_rejected_with_rejection_remark_valid(self):
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_REJECTED,
            "rejection_remark": "This is invalid",
        }

        self.assertIsNone(self.serializer._validate_approval(attrs))

    def test_approved_with_observation_log_comment_raises(self):
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED,
            "observation_log_comment": "Some comment",
        }

        with self.assertRaises(ValidationError) as e:
            self.serializer._validate_approval(attrs)

        self.assertIn("Comment for observation Log cannot be set with approval or rejection", str(e.exception))

    def test_rejected_with_observation_log_comment_raises(self):
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_REJECTED,
            "rejection_remark": "Rejected",
            "observation_log_comment": "Some comment",
        }

        with self.assertRaises(ValidationError) as e:
            self.serializer._validate_approval(attrs)

        self.assertIn("Comment for observation Log cannot be set with approval or rejection", str(e.exception))

    def test_approved_with_edits_without_comment_raises(self):
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
            "observation_log_comment": "",
        }

        with self.assertRaises(ValidationError) as e:
            self.serializer._validate_approval(attrs)

        self.assertIn("Approval with edits needs a comment, a VEX justification or VEX remediations", str(e.exception))

    def test_approved_with_edits_with_comment_valid(self):
        attrs = {
            "assessment_status": Assessment_Status.ASSESSMENT_STATUS_APPROVED_WITH_EDITS,
            "observation_log_comment": "Edits were made",
        }

        self.assertIsNone(self.serializer._validate_approval(attrs))

    def test_no_status_valid(self):
        attrs = {
            "rejection_remark": "",
        }

        self.assertIsNone(self.serializer._validate_approval(attrs))


class TestValidatePropagateBranches(BaseTestCase):
    """Tests for validate_propagate_branches of ProductSerializer and ProductGroupSerializer.

    Both methods delegate to the module level _validate_propagate_branches, so every case is
    exercised through both serializers to prove the delegation as well as the validation logic.
    """

    def setUp(self):
        super().setUp()
        self.serializers = (ProductSerializer(), ProductGroupSerializer())

    def _label(self, serializer):
        return type(serializer).__name__

    def test_none_returns_none(self):
        for serializer in self.serializers:
            with self.subTest(serializer=self._label(serializer)):
                self.assertIsNone(serializer.validate_propagate_branches(None))

    def test_valid_list_is_returned(self):
        value = [{"propagate_to": "release-.*"}, {"propagate_to": "main"}]
        for serializer in self.serializers:
            with self.subTest(serializer=self._label(serializer)):
                self.assertEqual(
                    [{"propagate_to": "release-.*"}, {"propagate_to": "main"}],
                    serializer.validate_propagate_branches(value),
                )

    def test_extra_keys_are_stripped(self):
        value = [{"propagate_to": "main", "unexpected": "x"}]
        for serializer in self.serializers:
            with self.subTest(serializer=self._label(serializer)):
                self.assertEqual([{"propagate_to": "main"}], serializer.validate_propagate_branches(value))

    def test_empty_list_returns_none(self):
        for serializer in self.serializers:
            with self.subTest(serializer=self._label(serializer)):
                self.assertIsNone(serializer.validate_propagate_branches([]))

    def test_items_without_propagate_to_are_skipped(self):
        value = [{"propagate_to": ""}, {"other": "x"}, {}]
        for serializer in self.serializers:
            with self.subTest(serializer=self._label(serializer)):
                self.assertIsNone(serializer.validate_propagate_branches(value))

    def test_mix_of_valid_and_skipped_items(self):
        value = [{"propagate_to": ""}, {"propagate_to": "main"}]
        for serializer in self.serializers:
            with self.subTest(serializer=self._label(serializer)):
                self.assertEqual([{"propagate_to": "main"}], serializer.validate_propagate_branches(value))

    def test_not_a_list_raises(self):
        for serializer in self.serializers:
            with self.subTest(serializer=self._label(serializer)):
                with self.assertRaises(ValidationError) as e:
                    serializer.validate_propagate_branches({"propagate_to": "main"})
                self.assertIn("propagate_branches must be a list or null.", str(e.exception))

    def test_item_not_a_dict_raises(self):
        for serializer in self.serializers:
            with self.subTest(serializer=self._label(serializer)):
                with self.assertRaises(ValidationError) as e:
                    serializer.validate_propagate_branches(["main"])
                self.assertIn("Each item must be a dictionary.", str(e.exception))

    def test_propagate_to_not_a_string_raises(self):
        for serializer in self.serializers:
            with self.subTest(serializer=self._label(serializer)):
                with self.assertRaises(ValidationError) as e:
                    serializer.validate_propagate_branches([{"propagate_to": 123}])
                self.assertIn("The 'propagate_to' field must be a string.", str(e.exception))

    def test_invalid_regex_raises(self):
        for serializer in self.serializers:
            with self.subTest(serializer=self._label(serializer)):
                with self.assertRaises(ValidationError) as e:
                    serializer.validate_propagate_branches([{"propagate_to": "["}])
                self.assertIn("propagate_to is not a valid regular expression", str(e.exception))


class TestValidateExemptBranches(BaseTestCase):
    def test_invalid_regex_raises(self):
        for serializer in (ProductSerializer(), ProductGroupSerializer()):
            with self.subTest(serializer=type(serializer).__name__):
                with self.assertRaises(ValidationError) as e:
                    serializer.validate_repository_branch_housekeeping_exempt_branches("release/(")
                self.assertIn("Exempt branches is not a valid regular expression", str(e.exception))

    def test_valid_regex_is_returned(self):
        serializer = ProductSerializer()
        self.assertEqual("release/.*", serializer.validate_repository_branch_housekeeping_exempt_branches("release/.*"))


class TestObservationUpdateSerializer(BaseTestCase):
    def test_changed_branch_marks_product_as_changed(self):
        product = Product.objects.create(name="product")
        branch_main = Branch.objects.create(product=product, name="main", is_default_branch=True)
        branch_feature = Branch.objects.create(product=product, name="feature")
        parser, _ = Parser.objects.get_or_create(
            name="Manual", defaults={"type": Parser_Type.TYPE_MANUAL, "source": Parser_Source.SOURCE_MANUAL}
        )
        observation = Observation.objects.create(
            title="observation",
            product=product,
            branch=branch_main,
            parser=parser,
            parser_severity=Severity.SEVERITY_HIGH,
            parser_status=Status.STATUS_OPEN,
            import_last_seen=timezone.now(),
        )
        last_change = timezone.now() - timedelta(days=1)
        Product.objects.filter(pk=product.pk).update(last_observation_change=last_change)
        observation = Observation.objects.get(pk=observation.pk)

        serializer = ObservationUpdateSerializer(
            observation,
            data={"branch": branch_feature.pk, "parser_severity": Severity.SEVERITY_HIGH},
            partial=True,
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()

        product.refresh_from_db()
        self.assertEqual(0, Observation_Log.objects.filter(observation=observation).count())
        self.assertGreater(product.last_observation_change, last_change)

    def test_docker_image_digest(self):
        product = Product.objects.create(name="product")
        parser, _ = Parser.objects.get_or_create(
            name="Manual", defaults={"type": Parser_Type.TYPE_MANUAL, "source": Parser_Source.SOURCE_MANUAL}
        )
        # The frontend sends name_tag unchanged, unless the name or the tag have been changed
        for tag, name_tag, expected_name_tag, expected_digest in (
            ("1.2", "app:1.2@sha256:abc", "app:1.2@sha256:abc", "sha256:abc"),
            ("1.3", "", "app:1.3", ""),
        ):
            with self.subTest(tag=tag):
                observation = Observation.objects.create(
                    title="observation",
                    product=product,
                    parser=parser,
                    parser_severity=Severity.SEVERITY_HIGH,
                    parser_status=Status.STATUS_OPEN,
                    import_last_seen=timezone.now(),
                    origin_docker_image_name_tag="app:1.2@sha256:abc",
                )

                serializer = ObservationUpdateSerializer(
                    observation,
                    data={
                        "title": "changed",
                        "parser_severity": Severity.SEVERITY_HIGH,
                        "origin_docker_image_name": "app",
                        "origin_docker_image_tag": tag,
                        "origin_docker_image_name_tag": name_tag,
                    },
                    partial=True,
                )
                self.assertTrue(serializer.is_valid(), serializer.errors)
                serializer.save()

                observation.refresh_from_db()
                self.assertEqual("app", observation.origin_docker_image_name)
                self.assertEqual(tag, observation.origin_docker_image_tag)
                self.assertEqual(expected_name_tag, observation.origin_docker_image_name_tag)
                self.assertEqual(expected_digest, observation.origin_docker_image_digest)


class TestObservationCreateSerializerWebhook(BaseTestCase):
    def _create(self, parser_status: str) -> Observation:
        product = Product.objects.create(name="product")
        parser, _ = Parser.objects.get_or_create(
            name="Manual", defaults={"type": Parser_Type.TYPE_MANUAL, "source": Parser_Source.SOURCE_MANUAL}
        )
        return ObservationCreateSerializer().create(
            {
                "product": product,
                "title": "observation",
                "parser": parser,
                "parser_severity": Severity.SEVERITY_HIGH,
                "parser_status": parser_status,
                "import_last_seen": timezone.now(),
            }
        )

    @patch("application.core.services.observation_log.get_current_user")
    @patch("application.core.api.serializers_observation.push_observation_to_issue_tracker")
    @patch("application.core.api.serializers_observation.check_security_gate_observation")
    @patch("application.core.api.serializers_observation.emit_observation_event")
    def test_active_observation_emits_created(self, mock_emit, _gate, _tracker, mock_user):
        mock_user.return_value = User.objects.create(username="author")
        observation = self._create(Status.STATUS_OPEN)

        mock_emit.assert_called_once_with(Webhook_Event_Type.OBSERVATION_CREATED, observation)
        self.assertEqual(Severity.NUMERICAL_SEVERITIES[Severity.SEVERITY_HIGH], observation.numerical_severity)

    @patch("application.core.services.observation_log.get_current_user")
    @patch("application.core.api.serializers_observation.push_observation_to_issue_tracker")
    @patch("application.core.api.serializers_observation.check_security_gate_observation")
    @patch("application.core.api.serializers_observation.emit_observation_event")
    def test_not_affected_observation_does_not_emit(self, mock_emit, _gate, _tracker, mock_user):
        mock_user.return_value = User.objects.create(username="author")
        self._create(Status.STATUS_NOT_AFFECTED)

        mock_emit.assert_not_called()


class TestObservationSerializerBranch(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.product = Product.objects.create(name="product")
        self.branch = Branch.objects.create(product=self.product, name="branch")
        # Settings changed after the branch has been loaded
        Branch.objects.filter(pk=self.branch.pk).update(purl="pkg:generic/changed", housekeeping_protect=True)
        parser, _ = Parser.objects.get_or_create(
            name="Manual", defaults={"type": Parser_Type.TYPE_MANUAL, "source": Parser_Source.SOURCE_MANUAL}
        )
        self.values = {
            "product": self.product,
            "branch": self.branch,
            "title": "observation",
            "parser": parser,
            "parser_severity": Severity.SEVERITY_HIGH,
            "parser_status": Status.STATUS_OPEN,
            "import_last_seen": timezone.now(),
        }

    def _assert_only_last_import_changed(self):
        branch = Branch.objects.get(pk=self.branch.pk)
        self.assertIsNotNone(branch.last_import)
        self.assertEqual("pkg:generic/changed", branch.purl)
        self.assertTrue(branch.housekeeping_protect)

    @patch("application.core.services.observation_log.get_current_user")
    def test_create_keeps_changed_branch_settings(self, mock_user):
        mock_user.return_value = User.objects.create(username="author")

        ObservationCreateSerializer().create(self.values)

        self._assert_only_last_import_changed()

    def test_update_keeps_changed_branch_settings(self):
        observation = Observation.objects.create(**self.values)

        ObservationUpdateSerializer().update(observation, {"description": "description"})

        self._assert_only_last_import_changed()


class TestBranchServiceProductChange(BaseTestCase):
    def test_validate_branch_product_change(self):
        branch = Branch(product=Product(name="product_1"), name="branch")
        with self.assertRaises(ValidationError) as e:
            BranchSerializer(branch).validate_product(Product(name="product_2"))

        self.assertEqual("[ErrorDetail(string='Product cannot be changed', code='invalid')]", str(e.exception))

    def test_validate_branch_product_unchanged(self):
        product = Product(name="product_1")
        branch = Branch(product=product, name="branch")
        self.assertEqual(product, BranchSerializer(branch).validate_product(product))

    def test_validate_service_product_change(self):
        service = Service(product=Product(name="product_1"), name="service")
        with self.assertRaises(ValidationError) as e:
            ServiceSerializer(service).validate_product(Product(name="product_2"))

        self.assertEqual("[ErrorDetail(string='Product cannot be changed', code='invalid')]", str(e.exception))

    def test_validate_service_product_unchanged(self):
        product = Product(name="product_1")
        service = Service(product=product, name="service")
        self.assertEqual(product, ServiceSerializer(service).validate_product(product))


class TestProductForeignKeyValidation(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.product_group = Product(name="product_group", is_product_group=True)
        self.license_policy = License_Policy(name="license_policy")

    @patch("application.core.api.serializers_product.user_has_permission")
    @patch("application.core.api.serializers_product.get_products")
    def test_validate_product_group_not_visible(self, mock_get_products, mock_user_has_permission):
        mock_get_products.return_value.filter.return_value.exists.return_value = False

        with self.assertRaises(ValidationError) as e:
            ProductSerializer().validate_product_group(self.product_group)

        self.assertEqual(
            "[ErrorDetail(string='Invalid pk \"None\" - object does not exist.', code='invalid')]",
            str(e.exception),
        )
        mock_user_has_permission.assert_not_called()

    @patch("application.core.api.serializers_product.get_products")
    def test_validate_product_group_not_visible_no_product_group(self, mock_get_products):
        mock_get_products.return_value.filter.return_value.exists.return_value = False

        with self.assertRaises(ValidationError) as e:
            ProductSerializer().validate_product_group(Product(name="product"))

        self.assertEqual(
            "[ErrorDetail(string='Invalid pk \"None\" - object does not exist.', code='invalid')]",
            str(e.exception),
        )

    @patch("application.core.api.serializers_product.user_has_permission")
    @patch("application.core.api.serializers_product.get_products")
    def test_validate_product_group_no_product_group(self, mock_get_products, mock_user_has_permission):
        mock_get_products.return_value.filter.return_value.exists.return_value = True

        with self.assertRaises(ValidationError) as e:
            ProductSerializer().validate_product_group(Product(name="product"))

        self.assertEqual(
            "[ErrorDetail(string='Product group must be a product group', code='invalid')]",
            str(e.exception),
        )
        mock_user_has_permission.assert_not_called()

    @patch("application.core.api.serializers_product.user_has_permission")
    @patch("application.core.api.serializers_product.get_products")
    def test_validate_product_group_no_permission(self, mock_get_products, mock_user_has_permission):
        mock_get_products.return_value.filter.return_value.exists.return_value = True
        mock_user_has_permission.return_value = False

        with self.assertRaises(ValidationError) as e:
            ProductSerializer().validate_product_group(self.product_group)

        self.assertEqual(
            "[ErrorDetail(string='You need the permission to edit the product group to add products to it', code='invalid')]",
            str(e.exception),
        )
        mock_user_has_permission.assert_called_with(self.product_group, Permissions.Product_Group_Edit)

    @patch("application.core.api.serializers_product.user_has_permission")
    @patch("application.core.api.serializers_product.get_products")
    def test_validate_product_group_permission(self, mock_get_products, mock_user_has_permission):
        mock_get_products.return_value.filter.return_value.exists.return_value = True
        mock_user_has_permission.return_value = True

        self.assertEqual(self.product_group, ProductSerializer().validate_product_group(self.product_group))
        mock_user_has_permission.assert_called_with(self.product_group, Permissions.Product_Group_Edit)

    @patch("application.core.api.serializers_product.get_highest_user_role")
    @patch("application.core.api.serializers_product.user_has_permission")
    @patch("application.core.api.serializers_product.get_products")
    def test_validate_product_group_changed_only_by_owner(
        self, mock_get_products, mock_user_has_permission, mock_get_highest_user_role
    ):
        mock_get_products.return_value.filter.return_value.exists.return_value = True
        mock_user_has_permission.return_value = True
        product = Product(name="product")

        mock_get_highest_user_role.return_value = Roles.Maintainer
        with self.assertRaises(ValidationError) as e:
            ProductSerializer(product).validate_product_group(self.product_group)
        self.assertEqual(
            "[ErrorDetail(string='You need to be an Owner of the product to add it to a product group', code='invalid')]",
            str(e.exception),
        )

        mock_get_highest_user_role.return_value = Roles.Owner
        self.assertEqual(self.product_group, ProductSerializer(product).validate_product_group(self.product_group))
        mock_get_highest_user_role.assert_called_with(product)

    @patch("application.core.api.serializers_product.user_has_permission")
    @patch("application.core.api.serializers_product.get_products")
    def test_validate_product_group_unchanged(self, mock_get_products, mock_user_has_permission):
        product = Product(name="product", product_group=self.product_group)

        self.assertEqual(self.product_group, ProductSerializer(product).validate_product_group(self.product_group))
        mock_get_products.assert_not_called()
        mock_user_has_permission.assert_not_called()

    @patch("application.core.api.serializers_product.user_has_permission")
    @patch("application.core.api.serializers_product.get_products")
    def test_validate_product_group_none(self, mock_get_products, mock_user_has_permission):
        product = Product(name="product", product_group=self.product_group)

        self.assertIsNone(ProductSerializer(product).validate_product_group(None))
        mock_get_products.assert_not_called()
        mock_user_has_permission.assert_not_called()

    @patch("application.core.api.serializers_product.get_license_policies")
    def test_validate_license_policy_not_visible(self, mock_get_license_policies):
        mock_get_license_policies.return_value.filter.return_value.exists.return_value = False

        with self.assertRaises(ValidationError) as e:
            ProductSerializer().validate_license_policy(self.license_policy)

        self.assertEqual(
            "[ErrorDetail(string='Invalid pk \"None\" - object does not exist.', code='invalid')]",
            str(e.exception),
        )

    @patch("application.core.api.serializers_product.get_license_policies")
    def test_validate_license_policy_visible(self, mock_get_license_policies):
        mock_get_license_policies.return_value.filter.return_value.exists.return_value = True

        self.assertEqual(self.license_policy, ProductGroupSerializer().validate_license_policy(self.license_policy))

    @patch("application.core.api.serializers_product.get_license_policies")
    def test_validate_license_policy_unchanged(self, mock_get_license_policies):
        product = Product(name="product", license_policy=self.license_policy)

        self.assertEqual(self.license_policy, ProductSerializer(product).validate_license_policy(self.license_policy))
        mock_get_license_policies.assert_not_called()
