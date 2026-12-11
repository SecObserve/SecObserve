from unittest import TestCase
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase as DjangoTestCase
from rest_framework.exceptions import ValidationError

from application.core.models import Product
from application.crypto_assets.models import Crypto_Asset
from application.crypto_assets.services.crypto_asset import (
    crypto_assets_bulk_delete,
    get_identity_hash,
)


class TestCryptoAsset(TestCase):
    def test_get_identity_hash(self):
        crypto_asset = Crypto_Asset(name="RSA-4096 public key", crypto_properties='{"size": 4096}', locations="a.pem")

        self.assertEqual(
            "a38a5ae70086f973313dde3edb2f240fa8c6a9c4d4b19b5fb622e0c0280569cb",
            get_identity_hash(crypto_asset),
        )

    def test_get_identity_hash_ignores_locations(self):
        crypto_asset_1 = Crypto_Asset(name="RSA-4096 public key", crypto_properties='{"size": 4096}', locations="a.pem")
        crypto_asset_2 = Crypto_Asset(name="RSA-4096 public key", crypto_properties='{"size": 4096}', locations="b.pem")

        self.assertEqual(get_identity_hash(crypto_asset_1), get_identity_hash(crypto_asset_2))

    def test_get_identity_hash_different_properties(self):
        crypto_asset_1 = Crypto_Asset(name="RSA-4096 public key", crypto_properties='{"fingerprint": "1"}')
        crypto_asset_2 = Crypto_Asset(name="RSA-4096 public key", crypto_properties='{"fingerprint": "2"}')

        self.assertNotEqual(get_identity_hash(crypto_asset_1), get_identity_hash(crypto_asset_2))


class TestCryptoAssetsBulkDelete(DjangoTestCase):
    @classmethod
    def setUpTestData(cls):
        # Loaded inside the class transaction, so the fixtures don't leak into other test classes
        with patch("application.core.signals.get_current_user", return_value=None):
            call_command("loaddata", "unittests/fixtures/unittests_fixtures.json")

    def setUp(self):
        self.product_1 = Product.objects.get(pk=1)
        self.asset_1 = Crypto_Asset.objects.create(product=self.product_1, name="asset_1", identity_hash="1")
        self.asset_2 = Crypto_Asset.objects.create(product=self.product_1, name="asset_2", identity_hash="2")
        self.asset_other = Crypto_Asset.objects.create(product=Product.objects.get(pk=2), name="other")

    def test_bulk_delete(self):
        crypto_assets_bulk_delete(self.product_1, [self.asset_1.pk])

        self.assertFalse(Crypto_Asset.objects.filter(pk=self.asset_1.pk).exists())
        self.assertTrue(Crypto_Asset.objects.filter(pk=self.asset_2.pk).exists())

    def test_bulk_delete_other_product(self):
        with self.assertRaises(ValidationError):
            crypto_assets_bulk_delete(self.product_1, [self.asset_1.pk, self.asset_other.pk])

        self.assertTrue(Crypto_Asset.objects.filter(pk=self.asset_1.pk).exists())

    def test_bulk_delete_not_existing(self):
        with self.assertRaises(ValidationError):
            crypto_assets_bulk_delete(self.product_1, [self.asset_1.pk, 999999])

        self.assertTrue(Crypto_Asset.objects.filter(pk=self.asset_1.pk).exists())
