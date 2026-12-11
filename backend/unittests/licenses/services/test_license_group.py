from json import dumps
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from django.test import override_settings

from application.audit_trail.models import Instance_Audit_Event
from application.licenses.models import License, License_Group
from application.licenses.services.license_group import (
    copy_license_group,
    import_scancode_licensedb,
)
from unittests.base_test_case import BaseTestCase


class TestImportScancodeLicensedb(BaseTestCase):
    @patch("application.licenses.services.license_group.enrich_licenses_from_scancode")
    @patch("application.licenses.services.license_group.requests.get")
    def test_import_scancode_licensedb(self, mock_get, mock_enrich):
        index = [
            {
                "license_key": "test-group-1",
                "category": "Test Category",
                "spdx_license_key": "Test-Group-1",
                "other_spdx_license_keys": [],
            }
        ]
        response = MagicMock()
        response.content = dumps(index).encode()
        mock_get.return_value = response
        mock_enrich.return_value = "ScanCode LicenseDB: licenses enriched: 1, cleared: 0, failed: 0"
        spdx_license = License.objects.create(spdx_id="Test-Group-1", name="Test Group 1")

        result = import_scancode_licensedb()

        self.assertEqual(
            "License Groups from ScanCode LicenseDB imported\n"
            + "ScanCode LicenseDB: licenses enriched: 1, cleared: 0, failed: 0",
            result,
        )
        mock_enrich.assert_called_once_with(index)
        license_group = License_Group.objects.get(name="Test Category (ScanCode LicenseDB)")
        self.assertEqual([spdx_license], list(license_group.licenses.all()))

    @patch("application.licenses.services.license_group.enrich_licenses_from_scancode")
    @patch("application.licenses.services.license_group.requests.get")
    def test_import_scancode_licensedb_without_enrichment(self, mock_get, mock_enrich):
        response = MagicMock()
        response.content = dumps([]).encode()
        mock_get.return_value = response

        result = import_scancode_licensedb(enrich_licenses=False)

        self.assertEqual("License Groups from ScanCode LicenseDB imported", result)
        mock_enrich.assert_not_called()

    @patch("application.licenses.services.license_group.requests.get")
    def test_import_scancode_licensedb_records_only_changes(self, mock_get):
        License.objects.create(spdx_id="License-A", name="License A")
        License.objects.create(spdx_id="License-B", name="License B")

        def import_index(category_b: str) -> None:
            index = [
                {"category": "Permissive", "spdx_license_key": "License-A"},
                {"category": category_b, "spdx_license_key": "License-B"},
            ]
            mock_get.return_value = MagicMock(content=dumps(index).encode())
            import_scancode_licensedb(enrich_licenses=False)

        import_index("Permissive")
        Instance_Audit_Event.objects.all().delete()

        # Same index, nothing has changed
        import_index("Permissive")
        self.assertFalse(Instance_Audit_Event.objects.exists())

        # License B moves to another category
        import_index("Copyleft")
        self.assertEqual(
            [
                ("Permissive (ScanCode LicenseDB)", "Changed", {"licenses": {"removed": ["License-B"]}}),
                ("Copyleft (ScanCode LicenseDB)", "Created"),
                ("Copyleft (ScanCode LicenseDB)", "Changed", {"licenses": {"added": ["License-B"]}}),
            ],
            [
                (name, action, changes) if action == "Changed" else (name, action)
                for name, action, changes in Instance_Audit_Event.objects.order_by("id").values_list(
                    "object_name", "action", "changes"
                )
            ],
        )

    @patch("application.licenses.services.license_group.requests.get")
    def test_import_scancode_licensedb_offline(self, mock_get):
        index = [{"license_key": "test-group-1", "category": "Test Offline", "spdx_license_key": "Test-Group-1"}]
        spdx_license = License.objects.create(spdx_id="Test-Group-1", name="Test Group 1")
        with TemporaryDirectory() as directory, override_settings(OFFLINE_DATA_DIR=directory):
            Path(directory, "scancode-licensedb").mkdir()
            Path(directory, "scancode-licensedb", "index.json").write_text(dumps(index), encoding="utf-8")

            import_scancode_licensedb(enrich_licenses=False)

        mock_get.assert_not_called()
        license_group = License_Group.objects.get(name="Test Offline (ScanCode LicenseDB)")
        self.assertEqual([spdx_license], list(license_group.licenses.all()))


class TestCopyLicenseGroup(BaseTestCase):
    def test_copy_license_group_records_licenses_in_one_event(self):
        source = License_Group.objects.create(name="source")
        source.licenses.add(
            License.objects.create(spdx_id="License-A", name="License A"),
            License.objects.create(spdx_id="License-B", name="License B"),
        )
        Instance_Audit_Event.objects.all().delete()

        copy = copy_license_group(source, "copy")

        self.assertEqual(["License-A", "License-B"], sorted(str(license) for license in copy.licenses.all()))
        self.assertEqual(
            [
                ("copy", "Created", None),
                ("copy", "Changed", {"licenses": {"added": ["License-A", "License-B"]}}),
            ],
            [
                (name, action, changes if action == "Changed" else None)
                for name, action, changes in Instance_Audit_Event.objects.order_by("id").values_list(
                    "object_name", "action", "changes"
                )
            ],
        )
