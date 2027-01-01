from unittest.mock import patch

from django.core.management import call_command
from rest_framework.serializers import ValidationError

from application.access_control.models import User
from application.commons.models import Settings
from application.core.models import Product
from application.notifications.types import Webhook_Event_Type
from application.rules.api.serializers import (
    GeneralRuleSerializer,
    ProductRuleSerializer,
    RuleApprovalSerializer,
)
from application.rules.models import Rule
from application.rules.types import Rule_Status, Rule_Type
from unittests.base_test_case import BaseTestCase


class TestRuleApprovalSerializer(BaseTestCase):
    """Tests for the validate method of RuleApprovalSerializer"""

    def test_approved_with_rejection_remark_raises(self):
        serializer = RuleApprovalSerializer()
        attrs = {
            "approval_status": Rule_Status.RULE_STATUS_APPROVED,
            "rejection_remark": "This should fail",
        }

        with self.assertRaises(ValidationError) as e:
            serializer.validate(attrs)

        self.assertIn("Remark for rejection cannot be set with approval", str(e.exception))

    def test_approved_without_rejection_remark_valid(self):
        serializer = RuleApprovalSerializer()
        attrs = {
            "approval_status": Rule_Status.RULE_STATUS_APPROVED,
            "rejection_remark": "",
        }

        new_attrs = serializer.validate(attrs)

        self.assertEqual(new_attrs, attrs)

    def test_rejected_without_rejection_remark_raises(self):
        serializer = RuleApprovalSerializer()
        attrs = {
            "approval_status": Rule_Status.RULE_STATUS_REJECTED,
            "rejection_remark": "",
        }

        with self.assertRaises(ValidationError) as e:
            serializer.validate(attrs)

        self.assertIn("Rejection needs a remark", str(e.exception))

    def test_rejected_with_rejection_remark_valid(self):
        serializer = RuleApprovalSerializer()
        attrs = {
            "approval_status": Rule_Status.RULE_STATUS_REJECTED,
            "rejection_remark": "This is invalid",
        }

        new_attrs = serializer.validate(attrs)

        self.assertEqual(new_attrs, attrs)


class TestRuleSerializerRegex(BaseTestCase):
    def test_invalid_regex_raises(self):
        for serializer in (GeneralRuleSerializer(), ProductRuleSerializer()):
            with self.subTest(serializer=type(serializer).__name__):
                with self.assertRaises(ValidationError) as e:
                    serializer.validate({"title": "CVE-2024-[0-9"})
                self.assertIn("title is not a valid regular expression", str(e.exception))

    def test_valid_regex_passes(self):
        for serializer in (GeneralRuleSerializer(), ProductRuleSerializer()):
            with self.subTest(serializer=type(serializer).__name__):
                attrs = {"title": "CVE-2024-[0-9]+", "origin_component_purl": "pkg:npm/.*"}
                self.assertEqual(attrs, serializer.validate(attrs))


class TestRuleSerializerRegoModule(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        patcher = patch("application.rules.api.serializers.validate_rego_module", side_effect=ValidationError("broken"))
        self.mock_validate = patcher.start()
        self.addCleanup(patcher.stop)

    def _errors(self, serializer_class, instance: Rule | None, data: dict) -> dict:
        serializer = serializer_class(instance, data=data, partial=True)
        serializer.is_valid()
        return serializer.errors

    def test_invalid_module_is_refused(self) -> None:
        for serializer_class in (GeneralRuleSerializer, ProductRuleSerializer):
            for instance in (None, Rule(name="rule", rego_module="old")):
                with self.subTest(serializer=serializer_class.__name__, instance=instance):
                    errors = self._errors(
                        serializer_class, instance, {"type": Rule_Type.RULE_TYPE_REGO, "rego_module": "new"}
                    )
                    self.assertEqual({"rego_module": ["broken"]}, errors)
                    self.mock_validate.assert_called_with("new")

    def test_module_is_validated_with_leading_blank_lines(self) -> None:
        for serializer_class in (GeneralRuleSerializer, ProductRuleSerializer):
            with self.subTest(serializer=serializer_class.__name__):
                self._errors(serializer_class, None, {"rego_module": "\n\npackage rule\n"})
                self.mock_validate.assert_called_once_with("\n\npackage rule\n")
                self.mock_validate.reset_mock()

    def test_unchanged_module_is_not_validated(self) -> None:
        for serializer_class in (GeneralRuleSerializer, ProductRuleSerializer):
            with self.subTest(serializer=serializer_class.__name__):
                data = {"type": Rule_Type.RULE_TYPE_REGO, "rego_module": "old", "enabled": False}
                self.assertEqual({}, self._errors(serializer_class, Rule(name="rule", rego_module="old"), data))
        self.mock_validate.assert_not_called()

    def test_empty_module_of_field_rule_is_not_validated(self) -> None:
        for serializer_class in (GeneralRuleSerializer, ProductRuleSerializer):
            with self.subTest(serializer=serializer_class.__name__):
                data = {"type": Rule_Type.RULE_TYPE_FIELDS, "rego_module": ""}
                self.assertNotIn("rego_module", self._errors(serializer_class, None, data))
        self.mock_validate.assert_not_called()


class TestProductRuleSerializerNotification(BaseTestCase):
    """The notification for product rules that need approval is triggered by the serializer."""

    def setUp(self) -> None:
        super().setUp()
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)
        self.product = Product.objects.get(pk=1)
        self.product.product_rules_need_approval = True
        self.product.save()

    @patch("application.rules.api.serializers.send_product_rule_approval_notification")
    @patch("application.rules.models.get_current_user")
    def test_create_sends_the_notification(self, mock_user, mock_send) -> None:
        mock_user.return_value = User.objects.get(pk=2)
        serializer = ProductRuleSerializer()

        rule = serializer.create({"product": self.product, "name": "new_rule", "description": "description"})

        self.assertEqual(Rule_Status.RULE_STATUS_NEEDS_APPROVAL, rule.approval_status)
        mock_send.assert_called_once_with(rule)

    @patch("application.rules.api.serializers.send_product_rule_approval_notification")
    @patch("application.rules.models.get_current_user")
    def test_update_sends_the_notification(self, mock_user, mock_send) -> None:
        mock_user.return_value = User.objects.get(pk=2)
        instance = Rule.objects.create(
            product=self.product, name="existing_rule", approval_status=Rule_Status.RULE_STATUS_APPROVED
        )
        serializer = ProductRuleSerializer()

        rule = serializer.update(instance, {"description": "changed"})

        self.assertEqual(Rule_Status.RULE_STATUS_NEEDS_APPROVAL, rule.approval_status)
        mock_send.assert_called_once_with(rule)


class TestRuleSerializerWebhookEvent(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)
        self.product = Product.objects.get(pk=1)
        self.user = User.objects.get(pk=2)
        patcher = patch("application.rules.api.serializers.emit_rule_event")
        self.mock_emit = patcher.start()
        self.addCleanup(patcher.stop)
        patcher = patch("application.rules.models.get_current_user", return_value=self.user)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _need_approval(self, needs: bool) -> None:
        self.product.product_rules_need_approval = needs
        self.product.save()
        settings = Settings.load()
        settings.feature_general_rules_need_approval = needs
        settings.save()

    def test_product_rule_create_needs_approval(self) -> None:
        self._need_approval(True)

        rule = ProductRuleSerializer().create({"product": self.product, "name": "r", "description": "d"})

        self.mock_emit.assert_called_once_with(Webhook_Event_Type.RULE_APPROVAL_REQUESTED, rule)

    def test_product_rule_create_auto_approved(self) -> None:
        self._need_approval(False)

        ProductRuleSerializer().create({"product": self.product, "name": "r", "description": "d"})

        self.mock_emit.assert_not_called()

    def test_product_rule_update_needs_approval(self) -> None:
        self._need_approval(True)
        instance = Rule.objects.create(product=self.product, name="r", approval_status=Rule_Status.RULE_STATUS_APPROVED)

        rule = ProductRuleSerializer().update(instance, {"description": "changed"})

        self.mock_emit.assert_called_once_with(Webhook_Event_Type.RULE_APPROVAL_REQUESTED, rule)

    def test_general_rule_create_needs_approval(self) -> None:
        self._need_approval(True)

        rule = GeneralRuleSerializer().create({"name": "g"})

        self.mock_emit.assert_called_once_with(Webhook_Event_Type.RULE_APPROVAL_REQUESTED, rule)

    def test_general_rule_update_needs_approval(self) -> None:
        self._need_approval(True)
        instance = Rule.objects.create(name="g", approval_status=Rule_Status.RULE_STATUS_APPROVED)

        rule = GeneralRuleSerializer().update(instance, {"description": "changed"})

        self.mock_emit.assert_called_once_with(Webhook_Event_Type.RULE_APPROVAL_REQUESTED, rule)

    def test_general_rule_update_auto_approved(self) -> None:
        self._need_approval(False)
        instance = Rule.objects.create(name="g", approval_status=Rule_Status.RULE_STATUS_APPROVED)

        GeneralRuleSerializer().update(instance, {"description": "changed"})

        self.mock_emit.assert_not_called()
