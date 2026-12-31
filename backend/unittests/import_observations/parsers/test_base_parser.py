from application.import_observations.parsers.base_parser import BaseParser
from unittests.base_test_case import BaseTestCase


class TestBaseParser(BaseTestCase):
    def test_get_purl_with_source_package(self):
        libssl3 = "pkg:deb/debian/libssl3@3.0.11-1?arch=amd64&distro=debian-12"
        bsdutils = "pkg:deb/debian/bsdutils@2.38.1-5%2Bdeb12u4?arch=amd64&distro=debian-12.15&epoch=1"
        cases = [
            # The source package has the same version or its version is unknown
            (libssl3, "3.0.11-1", "openssl", "3.0.11-1", f"{libssl3}&upstream=openssl"),
            (libssl3, "3.0.11-1", "openssl", "", f"{libssl3}&upstream=openssl"),
            (
                "pkg:apk/alpine/libssl3@3.0.8-r3",
                "3.0.8-r3",
                "openssl",
                "",
                "pkg:apk/alpine/libssl3@3.0.8-r3?upstream=openssl",
            ),
            # The source package has another version
            (
                bsdutils,
                "1:2.38.1-5+deb12u4",
                "util-linux",
                "2.38.1-5+deb12u4",
                f"{bsdutils}&upstream=util-linux%402.38.1-5%2Bdeb12u4",
            ),
            # The source package has the same name
            ("pkg:deb/debian/apt@2.6.2", "2.6.2", "apt", "2.6.2", "pkg:deb/debian/apt@2.6.2"),
            (
                "pkg:deb/debian/vim@9.0-1%2Bb1",
                "9.0-1+b1",
                "vim",
                "9.0-1",
                "pkg:deb/debian/vim@9.0-1%2Bb1?upstream=vim%409.0-1",
            ),
            # Nothing to add
            (libssl3, "3.0.11-1", "", "", libssl3),
            (f"{libssl3}&upstream=openssl", "3.0.11-1", "other", "1.0", f"{libssl3}&upstream=openssl"),
            (
                "pkg:rpm/rocky/openssl-libs@3.0.7-1.el9",
                "3.0.7-1.el9",
                "openssl",
                "",
                "pkg:rpm/rocky/openssl-libs@3.0.7-1.el9",
            ),
            ("pkg:deb/", "1.0", "openssl", "1.0", "pkg:deb/"),
            ("", "1.0", "openssl", "1.0", ""),
        ]
        for purl, version, source_name, source_version, expected_purl in cases:
            with self.subTest(purl=purl, source_name=source_name, source_version=source_version):
                self.assertEqual(
                    expected_purl,
                    BaseParser().get_purl_with_source_package(purl, version, source_name, source_version),
                )
