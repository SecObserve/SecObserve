import json
from datetime import timedelta
from typing import Any, Callable, Optional
from unittest.mock import patch

import requests
from django.utils import timezone

from application.core.models import Branch, Product
from application.import_observations.services.osv_delta_scan import (
    OSV_BUCKET_URL,
    get_changed_product_ids,
    get_component_index,
    read_changed_records,
)
from application.licenses.models import License_Component
from application.licenses.types import License_Policy_Evaluation_Result
from unittests.base_test_case import BaseTestCase


def _response(status_code: int, record: Optional[dict] = None) -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response._content = json.dumps(record or {}).encode()
    return response


def _affected(ecosystem: str, name: str) -> dict:
    return {"affected": [{"package": {"ecosystem": ecosystem, "name": name}}]}


def _get_records(responses: dict[str, requests.Response]) -> Callable[..., requests.Response]:
    def get(url: str, **kwargs: Any) -> requests.Response:
        return responses[url.removeprefix(f"{OSV_BUCKET_URL}/").removesuffix(".json")]

    return get


class TestOsvDeltaScan(BaseTestCase):
    def _create_component(self, product: Product, purl: str, branch: Optional[Branch] = None) -> None:
        License_Component.objects.create(
            identity_hash=purl,
            product=product,
            branch=branch,
            component_name=purl,
            component_purl=purl,
            evaluation_result=License_Policy_Evaluation_Result.RESULT_UNKNOWN,
            numerical_evaluation_result=License_Policy_Evaluation_Result.NUMERICAL_RESULTS[
                License_Policy_Evaluation_Result.RESULT_UNKNOWN
            ],
        )

    def test_get_component_index(self):
        product_a = Product.objects.create(name="a", osv_enabled=True, automatic_osv_scanning_enabled=True)
        product_b = Product.objects.create(name="b", osv_enabled=False, automatic_osv_scanning_enabled=False)
        branch_a = Branch.objects.create(
            name="main", product=product_a, osv_linux_distribution="Debian", osv_linux_release="12"
        )
        self._create_component(product_a, "pkg:pypi/Django@5.1.2")
        self._create_component(product_a, "pkg:maven/org.json/json@20190722")
        self._create_component(product_a, "pkg:generic/x@1")
        self._create_component(product_a, "pkg:deb/debian/openssl@3.0.15", branch_a)
        self._create_component(product_b, "pkg:pypi/flask@3.0.0")

        self.assertEqual(
            {
                "django": {"PyPI": {product_a.pk}},
                "org.json:json": {"Maven": {product_a.pk}},
                "openssl": {"Debian:12": {product_a.pk}},
            },
            get_component_index(),
        )

    def test_get_component_index_resolves_shared_purl_per_distribution(self):
        debian_12 = Product.objects.create(
            name="d12",
            osv_enabled=True,
            automatic_osv_scanning_enabled=True,
            osv_linux_distribution="Debian",
            osv_linux_release="12",
        )
        debian_11 = Product.objects.create(
            name="d11",
            osv_enabled=True,
            automatic_osv_scanning_enabled=True,
            osv_linux_distribution="Debian",
            osv_linux_release="11",
        )
        other = Product.objects.create(name="other", osv_enabled=True, automatic_osv_scanning_enabled=True)
        for product in (debian_12, debian_11, other):
            self._create_component(product, "pkg:deb/debian/openssl@3.0.15")
            self._create_component(product, "pkg:pypi/django@5.1.2")

        index = get_component_index()

        self.assertEqual({"Debian:12": {debian_12.pk}, "Debian:11": {debian_11.pk}}, index["openssl"])
        self.assertEqual({"PyPI": {debian_12.pk, debian_11.pk, other.pk}}, index["django"])

    def test_get_component_index_resolves_shared_purl_per_branch(self):
        product = Product.objects.create(name="p", osv_enabled=True, automatic_osv_scanning_enabled=True)
        branch = Branch.objects.create(
            name="main", product=product, osv_linux_distribution="Debian", osv_linux_release="12"
        )
        self._create_component(product, "pkg:deb/debian/openssl@3.0.15")
        self._create_component(product, "pkg:deb/debian/openssl@3.0.15", branch)

        self.assertEqual({"Debian:12": {product.pk}}, get_component_index()["openssl"])

    def test_get_component_index_uses_source_package(self):
        product = Product.objects.create(name="p", osv_enabled=True, automatic_osv_scanning_enabled=True)
        self._create_component(product, "pkg:deb/debian/libssl3@3.0.11-1?distro=debian-12&upstream=openssl")
        self._create_component(product, "pkg:apk/wolfi/libcrypto3@3.5.1-r0?arch=x86_64&upstream=openssl")
        # Advisories of Docker Hardened Images name the source package, the binary package or both
        self._create_component(product, "pkg:apk/dhi/libcurl@8.17.0-r1?distro=dhi-3.24.1&upstream=curl")

        dhi_alpine = "Docker Hardened Images:Alpine:3.24"
        self.assertEqual(
            {
                "openssl": {"Debian:12": {product.pk}},
                "libcrypto3": {"Wolfi": {product.pk}},
                "libcurl": {dhi_alpine: {product.pk}},
                "curl": {dhi_alpine: {product.pk}},
            },
            get_component_index(),
        )

    @patch("application.import_observations.services.osv_delta_scan.requests.get")
    def test_read_changed_records(self, mock_get):
        now = timezone.now()
        mock_get.return_value.__enter__.return_value.iter_lines.return_value = [
            f"{now.isoformat()},Ubuntu/UBUNTU-1",
            f"{(now - timedelta(minutes=1)).isoformat()},PyPI/GHSA-1",
            "not-a-timestamp,PyPI/GHSA-2",
            f"{(now - timedelta(days=2)).isoformat()},PyPI/GHSA-3",
            f"{now.isoformat()},PyPI/GHSA-4",
        ]

        self.assertEqual(
            ([("PyPI/GHSA-1", now - timedelta(minutes=1))], now),
            read_changed_records(now - timedelta(days=1), {"PyPI"}),
        )

    @patch("application.import_observations.services.osv_delta_scan.create_osv_session")
    def test_get_changed_product_ids_normalizes_pypi_names(self, mock_session):
        mock_session.return_value.__enter__.return_value.get.side_effect = _get_records(
            {"PyPI/GHSA-1": _response(200, _affected("PyPI", "Zope.Interface"))}
        )

        self.assertEqual({1}, get_changed_product_ids(["PyPI/GHSA-1"], {"zope-interface": {"PyPI": {1}}}))

    @patch("application.import_observations.services.osv_delta_scan.create_osv_session")
    def test_get_changed_product_ids_matches_ecosystem_prefix(self, mock_session):
        mock_session.return_value.__enter__.return_value.get.side_effect = _get_records(
            {
                "SUSE/SUSE-1": _response(200, _affected("SUSE:Linux Enterprise Server 15 SP5", "openssl")),
                "Debian/DSA-1": _response(200, _affected("Debian:11", "openssl")),
            }
        )
        index = {"openssl": {"SUSE:Linux Enterprise Server 15": {1}, "Debian:12": {2}}}

        self.assertEqual({1}, get_changed_product_ids(["SUSE/SUSE-1", "Debian/DSA-1"], index))

    @patch("application.import_observations.services.osv_delta_scan.create_osv_session")
    def test_get_changed_product_ids_skips_removed_record(self, mock_session):
        mock_session.return_value.__enter__.return_value.get.side_effect = _get_records(
            {
                "PyPI/GHSA-1": _response(404),
                "PyPI/GHSA-2": _response(200, _affected("PyPI", "django")),
            }
        )

        self.assertEqual({2}, get_changed_product_ids(["PyPI/GHSA-1", "PyPI/GHSA-2"], {"django": {"PyPI": {2}}}))

    @patch("application.import_observations.services.osv_delta_scan.create_osv_session")
    def test_get_changed_product_ids_skips_failing_records(self, mock_session):
        invalid_json = _response(200)
        invalid_json._content = b"not json"
        mock_session.return_value.__enter__.return_value.get.side_effect = _get_records(
            {
                "PyPI/GHSA-1": _response(403),
                "PyPI/GHSA-2": _response(200, _affected("PyPI", "django")),
                "PyPI/GHSA-3": invalid_json,
            }
        )

        self.assertEqual(
            {2}, get_changed_product_ids(["PyPI/GHSA-1", "PyPI/GHSA-2", "PyPI/GHSA-3"], {"django": {"PyPI": {2}}})
        )

    @patch("application.import_observations.services.osv_delta_scan.create_osv_session")
    def test_get_changed_product_ids_retries_broken_download(self, mock_session):
        mock_session.return_value.__enter__.return_value.get.side_effect = [
            requests.exceptions.ChunkedEncodingError("Connection broken"),
            _response(200, _affected("PyPI", "django")),
        ]

        self.assertEqual({2}, get_changed_product_ids(["PyPI/GHSA-1"], {"django": {"PyPI": {2}}}))

    @patch("application.import_observations.services.osv_delta_scan.create_osv_session")
    def test_get_changed_product_ids_raises_when_bucket_unavailable(self, mock_session):
        mock_session.return_value.__enter__.return_value.get.side_effect = _get_records({"PyPI/GHSA-1": _response(503)})

        with self.assertRaises(requests.HTTPError):
            get_changed_product_ids(["PyPI/GHSA-1"], {"django": {"PyPI": {2}}})

    @patch("application.import_observations.services.osv_delta_scan.create_osv_session")
    def test_get_changed_product_ids_skips_record_that_is_no_object(self, mock_session):
        not_an_object = _response(200)
        not_an_object._content = b"null"
        mock_session.return_value.__enter__.return_value.get.side_effect = _get_records(
            {"PyPI/GHSA-1": not_an_object, "PyPI/GHSA-2": _response(200, _affected("PyPI", "django"))}
        )

        self.assertEqual({2}, get_changed_product_ids(["PyPI/GHSA-1", "PyPI/GHSA-2"], {"django": {"PyPI": {2}}}))

    @patch("application.import_observations.services.osv_delta_scan.create_osv_session")
    def test_get_changed_product_ids_skips_record_with_unexpected_structure(self, mock_session):
        mock_session.return_value.__enter__.return_value.get.side_effect = _get_records(
            {
                "PyPI/GHSA-1": _response(200, {"affected": [{"package": ["PyPI", "django"]}, 1]}),
                "PyPI/GHSA-2": _response(200, _affected("PyPI", "django")),
            }
        )

        self.assertEqual({2}, get_changed_product_ids(["PyPI/GHSA-1", "PyPI/GHSA-2"], {"django": {"PyPI": {2}}}))
