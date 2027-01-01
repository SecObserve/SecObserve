from unittest.mock import patch

from application.core.models import Product
from application.rules.models import Rule
from application.rules.queries.rule import (
    get_general_rule_by_id_for_update,
    get_product_rule_by_id_for_update,
)
from unittests.base_test_case import BaseTestCase


class TestGetRuleByIdForUpdate(BaseTestCase):
    def test_rule_is_locked(self):
        # SQLite ignores select_for_update(), so concurrent approvals cannot be exercised here
        general_rule = Rule.objects.create(name="general_rule")
        product_rule = Rule.objects.create(name="product_rule", product=Product.objects.create(name="product"))

        for get_rule, rule, other_rule in (
            (get_general_rule_by_id_for_update, general_rule, product_rule),
            (get_product_rule_by_id_for_update, product_rule, general_rule),
        ):
            with self.subTest(get_rule=get_rule.__name__):
                with patch(
                    "application.rules.models.Rule.objects.select_for_update", return_value=Rule.objects.all()
                ) as select_for_update_mock:
                    self.assertEqual(rule, get_rule(rule.pk))
                    select_for_update_mock.assert_called_once_with()

                self.assertIsNone(get_rule(other_rule.pk))
