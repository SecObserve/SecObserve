from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import override_settings

from application.commons.services.offline_data import get_offline_data_path
from unittests.base_test_case import BaseTestCase


class TestOfflineData(BaseTestCase):
    @override_settings(OFFLINE_DATA_DIR="")
    def test_not_configured(self):
        self.assertIsNone(get_offline_data_path("licenses.json"))

    def test_path(self):
        with TemporaryDirectory() as directory, override_settings(OFFLINE_DATA_DIR=directory):
            self.assertEqual(
                Path(directory).resolve() / "scancode-licensedb" / "mit.json",
                get_offline_data_path("scancode-licensedb/mit.json"),
            )

    def test_outside_of_directory(self):
        with TemporaryDirectory() as directory, override_settings(OFFLINE_DATA_DIR=directory):
            with self.assertRaisesRegex(ValueError, "outside of OFFLINE_DATA_DIR"):
                get_offline_data_path("scancode-licensedb/../../passwd")
