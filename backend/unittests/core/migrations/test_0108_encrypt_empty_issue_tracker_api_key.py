from importlib import import_module

from django.apps import apps
from django.db import connection
from django.test import TestCase

from application.core.models import Product

reencrypt_issue_tracker_api_key = import_module(
    "application.core.migrations.0088_resave_encrypt_issue_tracker_api_key"
).reencrypt_issue_tracker_api_key
encrypt_empty_issue_tracker_api_key = import_module(
    "application.core.migrations.0108_encrypt_empty_issue_tracker_api_key"
).encrypt_empty_issue_tracker_api_key


class TestEncryptIssueTrackerApiKey(TestCase):
    def test_plaintext_keys_are_readable_after_migrations(self) -> None:
        with_key = Product.objects.create(name="with_key")
        without_key = Product.objects.create(name="without_key")
        # As after the AlterField in core 0087: the stored values are still plaintext
        with connection.cursor() as cursor:
            for product, plaintext in [(with_key, "secret"), (without_key, "")]:
                cursor.execute(
                    "UPDATE core_product SET issue_tracker_api_key = %s WHERE id = %s", [plaintext, product.pk]
                )

        schema_editor = connection.schema_editor()
        reencrypt_issue_tracker_api_key(apps, schema_editor)
        encrypt_empty_issue_tracker_api_key(apps, schema_editor)

        self.assertEqual("secret", Product.objects.get(pk=with_key.pk).issue_tracker_api_key)
        self.assertEqual("", Product.objects.get(pk=without_key.pk).issue_tracker_api_key)
