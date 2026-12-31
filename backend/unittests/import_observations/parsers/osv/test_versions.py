from application.import_observations.parsers.osv.versions import (
    parse_apk_version,
    parse_deb_version,
)
from unittests.base_test_case import BaseTestCase


class TestVersions(BaseTestCase):
    def test_deb_older(self):
        for older, newer in (
            ("1.0~rc1", "1.0"),
            ("1.0", "1.0a"),
            ("1.0a", "1.0+"),
            ("1.9", "1.10"),
            ("3.0.11-1~deb12u1", "3.0.11-1"),
            ("2.38.1-5", "2.38.1-5+deb12u4"),
            ("2.39.2-1.1", "1:2.30"),
            ("0", "1:2.39.2-1.1"),
            ("1.0-1-2", "1.0-2-1"),
        ):
            with self.subTest(older=older, newer=newer):
                self.assertLess(parse_deb_version(older), parse_deb_version(newer))

    def test_deb_equal(self):
        self.assertEqual(parse_deb_version("1.0"), parse_deb_version("0:1.0-0"))

    def test_deb_invalid(self):
        for version in (None, "", "abc", "x:1.0", "1.0 1", "1.0_1"):
            with self.subTest(version=version):
                self.assertIsNone(parse_deb_version(version))

    def test_apk_older(self):
        for older, newer in (
            ("1.37.0-r9", "1.37.0-r10"),
            ("1.9", "1.10"),
            ("1.2", "1.2.1"),
            ("1.02", "1.1"),
            ("1.0", "1.0a"),
            ("1.0a", "1.0.1"),
            ("1.0_alpha2", "1.0_beta1"),
            ("1.0_rc1", "1.0"),
            ("1.0", "1.0_p1"),
            ("1.0_git20240101", "1.0_p1"),
            ("0", "0_git20240101-r0"),
        ):
            with self.subTest(older=older, newer=newer):
                self.assertLess(parse_apk_version(older), parse_apk_version(newer))

    def test_apk_equal(self):
        self.assertEqual(parse_apk_version("1.9.5p2"), parse_apk_version("1.9.5_p2-r0"))

    def test_apk_invalid(self):
        for version in (None, "", "abc", "1.0_foo1", "1.0-1", "1:1.0"):
            with self.subTest(version=version):
                self.assertIsNone(parse_apk_version(version))
