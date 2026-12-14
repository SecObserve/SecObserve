from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from application.core.models import Product
from application.crypto_assets.models import (
    Crypto_Asset,
    Crypto_Asset_Component_Relation,
)
from application.import_observations.models import Vulnerability_Check
from application.import_observations.services.import_crypto_assets import (
    process_crypto_assets,
)
from application.licenses.models import License_Component

FILENAME = "test_import_crypto_assets.json"


class TestImportCryptoAssets(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Loaded inside the class transaction, so the fixtures don't leak into other test classes
        with patch("application.core.signals.get_current_user", return_value=None):
            call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)

    def setUp(self):
        self.vulnerability_check = Vulnerability_Check(product=Product.objects.get(pk=1), filename=FILENAME)

    def _assets(self) -> list[Crypto_Asset]:
        return list(Crypto_Asset.objects.filter(upload_filename=FILENAME).order_by("name"))

    def _asset(self, name: str, properties: str, locations: str, key_size=None) -> Crypto_Asset:
        return Crypto_Asset(name=name, crypto_properties=properties, locations=locations, key_size=key_size)

    def test_new_assets_with_duplicates(self):
        numbers = process_crypto_assets(
            [
                self._asset("key", '{"fingerprint": "1"}', "a.pem"),
                self._asset("key", '{"fingerprint": "2"}', "b.pem"),
                self._asset("key", '{"fingerprint": "1"}', "c.pem\na.pem"),
            ],
            self.vulnerability_check,
        )

        self.assertEqual((2, 0, 0), numbers)
        self.assertEqual(2, self.vulnerability_check.last_import_crypto_assets_new)
        self.assertEqual(0, self.vulnerability_check.last_import_crypto_assets_updated)
        self.assertEqual(0, self.vulnerability_check.last_import_crypto_assets_deleted)

        assets = self._assets()
        self.assertEqual(2, len(assets))
        self.assertEqual(["a.pem\nc.pem", "b.pem"], sorted(asset.locations for asset in assets))
        for asset in assets:
            self.assertEqual(self.vulnerability_check.product, asset.product)
            self.assertIsNone(asset.branch)
            self.assertIsNone(asset.origin_service)
            self.assertEqual(64, len(asset.identity_hash))

    def test_reimport_unchanged_changed_deleted(self):
        process_crypto_assets(
            [
                self._asset("unchanged", "{}", "a.pem"),
                self._asset("changed", "{}", "a.pem", 2048),
                self._asset("deleted", "{}", "a.pem"),
            ],
            self.vulnerability_check,
        )
        before = {asset.name: asset for asset in self._assets()}
        past = timezone.now() - timedelta(days=1)
        Crypto_Asset.objects.filter(upload_filename=FILENAME).update(last_change=past, import_last_seen=past)

        numbers = process_crypto_assets(
            [
                self._asset("unchanged", "{}", "a.pem"),
                self._asset("changed", "{}", "b.pem", 4096),
                self._asset("new", "{}", "a.pem"),
            ],
            self.vulnerability_check,
        )

        self.assertEqual((1, 2, 1), numbers)

        after = {asset.name: asset for asset in self._assets()}
        self.assertEqual({"unchanged", "changed", "new"}, set(after.keys()))

        unchanged = after["unchanged"]
        self.assertEqual(before["unchanged"].pk, unchanged.pk)
        self.assertEqual(past, unchanged.last_change)
        self.assertGreater(unchanged.import_last_seen, past)

        changed = after["changed"]
        self.assertEqual(before["changed"].pk, changed.pk)
        self.assertEqual("b.pem", changed.locations)
        self.assertEqual(4096, changed.key_size)
        self.assertGreater(changed.last_change, past)

    def test_reimport_lifecycle_change_keeps_asset(self):
        process_crypto_assets([self._asset("key", '{"state": "active"}', "a.pem")], self.vulnerability_check)
        before = self._assets()[0]

        numbers = process_crypto_assets(
            [self._asset("key", '{"state": "compromised"}', "a.pem")], self.vulnerability_check
        )

        self.assertEqual((0, 1, 0), numbers)
        after = self._assets()[0]
        self.assertEqual(before.pk, after.pk)
        self.assertEqual('{"state": "compromised"}', after.crypto_properties)

    def test_reimport_quantum_level_change(self):
        key = self._asset("key", "{}", "a.pem")
        process_crypto_assets([key], self.vulnerability_check)

        # e.g. the algorithm of the key now has a level
        key = self._asset("key", "{}", "a.pem")
        key.nist_quantum_security_level = 0
        key.material_type = "public-key"
        numbers = process_crypto_assets([key], self.vulnerability_check)

        self.assertEqual((0, 1, 0), numbers)
        asset = self._assets()[0]
        self.assertEqual(0, asset.nist_quantum_security_level)
        self.assertEqual("public-key", asset.material_type)

    def test_other_file_not_touched(self):
        process_crypto_assets([self._asset("key", "{}", "a.pem")], self.vulnerability_check)

        other_check = Vulnerability_Check(product=self.vulnerability_check.product, filename="other.json")
        process_crypto_assets([], other_check)

        self.assertEqual(1, len(self._assets()))

    def test_empty_import_deletes(self):
        process_crypto_assets([self._asset("key", "{}", "a.pem")], self.vulnerability_check)
        numbers = process_crypto_assets([], self.vulnerability_check)

        self.assertEqual((0, 0, 1), numbers)
        self.assertEqual(0, len(self._assets()))

    def test_unchanged_reimport_counts_updated(self):
        process_crypto_assets([self._asset("key", "{}", "a.pem")], self.vulnerability_check)
        numbers = process_crypto_assets([self._asset("key", "{}", "a.pem")], self.vulnerability_check)

        self.assertEqual((0, 1, 0), numbers)
        self.vulnerability_check.refresh_from_db()
        self.assertEqual(0, self.vulnerability_check.last_import_crypto_assets_new)
        self.assertEqual(1, self.vulnerability_check.last_import_crypto_assets_updated)
        self.assertEqual(0, self.vulnerability_check.last_import_crypto_assets_deleted)

    def test_empty_import_numbers_none(self):
        numbers = process_crypto_assets([], self.vulnerability_check)

        self.assertEqual((0, 0, 0), numbers)
        self.vulnerability_check.refresh_from_db()
        self.assertIsNone(self.vulnerability_check.last_import_crypto_assets_new)
        self.assertIsNone(self.vulnerability_check.last_import_crypto_assets_updated)
        self.assertIsNone(self.vulnerability_check.last_import_crypto_assets_deleted)

    def _relations(self) -> set[tuple[str, str]]:
        return {
            (asset.name, related_asset.name)
            for asset in Crypto_Asset.objects.filter(upload_filename=FILENAME)
            for related_asset in asset.related_assets.all()
        }

    def _assets_with_relations(self, with_key_relation: bool) -> list[Crypto_Asset]:
        algorithm = self._asset("RSA-2048", "{}", "a.pem")
        public_key = self._asset("public key", "{}", "a.pem")
        certificate = self._asset("certificate", "{}", "a.pem")
        certificate.unsaved_related_assets = [algorithm, public_key]
        if with_key_relation:
            public_key.unsaved_related_assets = [algorithm]
        return [algorithm, public_key, certificate]

    def test_relations_created_and_removed(self):
        process_crypto_assets(self._assets_with_relations(True), self.vulnerability_check)
        self.assertEqual(
            {("certificate", "RSA-2048"), ("certificate", "public key"), ("public key", "RSA-2048")},
            self._relations(),
        )

        process_crypto_assets(self._assets_with_relations(False), self.vulnerability_check)
        self.assertEqual({("certificate", "RSA-2048"), ("certificate", "public key")}, self._relations())

        used_by = Crypto_Asset.objects.get(upload_filename=FILENAME, name="RSA-2048").used_by.all()
        self.assertEqual(["certificate"], [asset.name for asset in used_by])

    def test_relations_of_duplicates_combined(self):
        algorithm = self._asset("RSA-2048", "{}", "a.pem")
        key_1 = self._asset("key", "{}", "a.pem")
        key_2 = self._asset("key", "{}", "b.pem")
        key_1.unsaved_related_assets = [algorithm]
        key_2.unsaved_related_assets = [algorithm]

        process_crypto_assets([algorithm, key_1, key_2], self.vulnerability_check)

        self.assertEqual({("key", "RSA-2048")}, self._relations())

    def test_relations_of_deleted_asset(self):
        process_crypto_assets(self._assets_with_relations(True), self.vulnerability_check)

        assets = self._assets_with_relations(True)
        process_crypto_assets([assets[0], assets[1]], self.vulnerability_check)

        self.assertEqual({("public key", "RSA-2048")}, self._relations())

    def _component(self, name: str) -> License_Component:
        return License_Component.objects.create(
            identity_hash=name * 64,
            product=self.vulnerability_check.product,
            upload_filename=FILENAME,
            component_name=name,
            component_name_version=name,
            numerical_evaluation_result=3,
        )

    def _component_relations(self) -> set[tuple[str, str, str]]:
        return {
            (relation.crypto_asset.name, relation.license_component.component_name, relation.relation_type)
            for relation in Crypto_Asset_Component_Relation.objects.filter(crypto_asset__upload_filename=FILENAME)
        }

    def test_component_relations_created_combined_and_removed(self):
        component_a = self._component("a")
        component_b = self._component("b")
        # The parser's unsaved license component only needs the identity_hash of the saved one
        unsaved_a = License_Component(identity_hash=component_a.identity_hash)
        unsaved_b = License_Component(identity_hash=component_b.identity_hash)
        # Not imported, e.g. because license management is switched off
        unsaved_c = License_Component(identity_hash="c" * 64)

        key_1 = self._asset("key", "{}", "a.pem")
        key_2 = self._asset("key", "{}", "b.pem")
        key_1.unsaved_component_relations = [("provides", unsaved_a), ("uses", unsaved_b)]
        key_2.unsaved_component_relations = [("provides", unsaved_a), ("uses", unsaved_c)]
        process_crypto_assets([key_1, key_2], self.vulnerability_check)

        self.assertEqual({("key", "a", "provides"), ("key", "b", "uses")}, self._component_relations())

        key = self._asset("key", "{}", "a.pem")
        key.unsaved_component_relations = [("uses", unsaved_b)]
        process_crypto_assets([key], self.vulnerability_check)

        self.assertEqual({("key", "b", "uses")}, self._component_relations())

        component_b.delete()
        self.assertEqual(set(), self._component_relations())
