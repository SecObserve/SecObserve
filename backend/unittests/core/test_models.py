from datetime import timedelta

from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from application.core.models import Component, Observation, Product
from application.import_observations.models import Parser
from unittests.base_test_case import BaseTestCase


class TestParser(BaseTestCase):
    def test_str(self):
        parser = Parser(name="parser_name")
        self.assertEqual("parser_name", str(parser))


class TestObservation(BaseTestCase):
    def test_str(self):
        product = Product(name="product_name")
        observation = Observation(title="observation_title", product=product)
        self.assertEqual("product_name / observation_title", str(observation))

    def test_save(self):
        call_command(
            "loaddata",
            [
                "unittests/fixtures/unittests_fixtures.json",
            ],
            verbosity=0,
        )
        product = Product.objects.get(pk=1)

        observation = Observation(
            title="observation_title",
            product=product,
            import_last_seen=timezone.now(),
            parser=Parser.objects.first(),
            origin_component_name="component",
            origin_component_version="1.0.0",
        )
        observation.save()

        # check if pre_save signal is working
        self.assertEqual("4d0ea3fe1e7e00756da57c54073dd41e2e140ecf6b139d0780c3dedecd08db75", observation.identity_hash)
        self.assertEqual("component:1.0.0", observation.origin_component_name_version)
        product.refresh_from_db()
        self.assertTrue(1, product.has_component)


class TestObservationManager(BaseTestCase):
    def setUp(self):
        super().setUp()
        call_command(
            "loaddata",
            [
                "unittests/fixtures/unittests_fixtures.json",
            ],
            verbosity=0,
        )
        self.component = Component.objects.create(
            identity_hash="identity_hash",
            name="component",
            version="1.0.0",
            name_version="component:1.0.0",
        )
        Observation.objects.create(
            title="observation_manager_test",
            product=Product.objects.get(pk=1),
            import_last_seen=timezone.now(),
            parser=Parser.objects.first(),
            origin_component=self.component,
            origin_component_name="component",
            origin_component_version="1.0.0",
        )


class TestProductSave(BaseTestCase):
    def test_instance_loaded_before_a_change_does_not_reset_change_timestamps(self):
        product = Product.objects.create(name="product")
        stale_product = Product.objects.get(pk=product.pk)
        product.last_observation_change = timezone.now() + timedelta(minutes=1)
        product.last_license_change = timezone.now() + timedelta(minutes=2)
        product.save()

        stale_product.description = "description"
        stale_product.save()

        saved_product = Product.objects.get(pk=product.pk)
        self.assertEqual("description", saved_product.description)
        self.assertEqual(product.last_observation_change, saved_product.last_observation_change)
        self.assertEqual(product.last_license_change, saved_product.last_license_change)

    def test_instance_loaded_before_an_import_does_not_reset_its_results(self):
        product = Product.objects.create(name="product")
        stale_product = Product.objects.get(pk=product.pk)
        Product.objects.filter(pk=stale_product.pk).update(has_source=True, security_gate_passed=False)
        product_group = Product.objects.create(name="product_group", is_product_group=True)

        stale_product.description = "description"
        stale_product.product_group = product_group
        stale_product.save()

        saved_product = Product.objects.get(pk=stale_product.pk)
        self.assertEqual("description", saved_product.description)
        self.assertEqual(product_group, saved_product.product_group)
        self.assertTrue(saved_product.has_source)
        self.assertIs(saved_product.security_gate_passed, False)

    def test_changed_timestamp_is_saved(self):
        product = Product.objects.create(name="product")
        last_license_change = product.last_license_change

        product.last_observation_change = timezone.now() + timedelta(minutes=1)
        product.save()

        saved_product = Product.objects.get(pk=product.pk)
        self.assertEqual(product.last_observation_change, saved_product.last_observation_change)
        self.assertEqual(last_license_change, saved_product.last_license_change)

    def test_changed_field_of_partly_loaded_product_is_saved(self):
        product = Product.objects.create(name="product")
        partly_loaded_product = Product.objects.only("name").get(pk=product.pk)

        # Reading the field loads it from the database
        self.assertFalse(partly_loaded_product.has_source)
        partly_loaded_product.has_source = True
        partly_loaded_product.save()

        self.assertTrue(Product.objects.get(pk=product.pk).has_source)
