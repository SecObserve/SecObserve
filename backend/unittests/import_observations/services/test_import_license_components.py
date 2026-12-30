from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from application.core.models import Product
from application.import_observations.models import Vulnerability_Check
from application.import_observations.services.import_license_components import (
    _update_vulnerability_check,
)


class TestUpdateVulnerabilityCheck(TestCase):
    def test_keeps_changed_product_settings(self):
        last_change = timezone.now() - timedelta(days=1)
        product = Product.objects.create(name="product", last_license_change=last_change)
        vulnerability_check = Vulnerability_Check.objects.create(product=product, filename="sbom.json")
        # Settings changed after the product has been loaded
        Product.objects.filter(pk=product.pk).update(description="changed", security_gate_threshold_critical=7)

        _update_vulnerability_check(vulnerability_check, "scanner", (1, 0, 0))

        product = Product.objects.get(pk=product.pk)
        self.assertEqual("changed", product.description)
        self.assertEqual(7, product.security_gate_threshold_critical)
        self.assertGreater(product.last_license_change, last_change)
