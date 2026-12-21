from datetime import datetime, timezone

from application.core.models import Product
from application.crypto_assets.models import Crypto_Asset
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)
from unittests.authorization.services.test_authorization import (
    prepare_authorization_groups,
)

FIXED_DATE = datetime(2026, 1, 1, tzinfo=timezone.utc)


class TestAuthorizationCryptoAssets(TestAuthorizationBase):
    def setUp(self):
        super().setUp()
        for pk, product_name in ((1, "db_product_internal"), (2, "db_product_external"), (3, "db_product_internal")):
            Crypto_Asset.objects.create(
                pk=pk,
                product=Product.objects.get(name=product_name),
                identity_hash=f"hash_{pk}",
                name=f"crypto_asset_{pk}",
                asset_type="algorithm",
                crypto_properties='{"assetType": "algorithm"}',
                locations="etc/ssl/cert.pem",
            )
        # Asset 3 uses asset 1, like a certificate uses a key
        Crypto_Asset.objects.get(pk=3).related_assets.add(1)
        Crypto_Asset.objects.filter(pk__in=[1, 2, 3]).update(
            created=FIXED_DATE, import_last_seen=FIXED_DATE, last_change=FIXED_DATE
        )

    def test_authorization_crypto_assets_product_member(self):
        self._test_authorization_crypto_assets()

    def test_authorization_crypto_assets_product_authorization_group_member(self):
        prepare_authorization_groups()
        self._test_authorization_crypto_assets()

    def _test_authorization_crypto_assets(self):
        expected_data = f"{{'count': 3, 'next': None, 'previous': None, 'results': [{_item(1, 1, 'crypto_asset_3')}, {_item(2, 2)}, {_item(3, 1)}]}}"
        self._test_api(APITest("db_admin", "get", "/api/crypto_assets/", None, 200, expected_data))

        expected_data = f"{{'count': 2, 'next': None, 'previous': None, 'results': [{_item(1, 1, 'crypto_asset_3')}, {_item(3, 1)}]}}"
        self._test_api(APITest("db_internal_write", "get", "/api/crypto_assets/", None, 200, expected_data))

        expected_data = f"{{'count': 1, 'next': None, 'previous': None, 'results': [{_item(2, 2)}]}}"
        self._test_api(APITest("db_admin", "get", "/api/crypto_assets/?product=2", None, 200, expected_data))

        expected_data = f"{{'count': 2, 'next': None, 'previous': None, 'results': [{_item(1, 1, 'crypto_asset_3')}, {_item(3, 1)}]}}"
        self._test_api(APITest("db_admin", "get", "/api/crypto_assets/?product_group=3", None, 200, expected_data))

        # Assets that use asset 1
        expected_data = f"{{'count': 1, 'next': None, 'previous': None, 'results': [{_item(3, 1)}]}}"
        self._test_api(APITest("db_internal_write", "get", "/api/crypto_assets/?uses=1", None, 200, expected_data))

        # Assets that are used by asset 3
        expected_data = f"{{'count': 1, 'next': None, 'previous': None, 'results': [{_item(1, 1, 'crypto_asset_3')}]}}"
        self._test_api(APITest("db_internal_write", "get", "/api/crypto_assets/?used_by=3", None, 200, expected_data))

        expected_data = "{'id': 1, 'branch_name': '', 'origin_service_name': '', 'used_by_names': 'crypto_asset_3', 'product_name': 'db_product_internal', 'product_group_name': 'db_product_group', 'component_relations': [], 'identity_hash': 'hash_1', 'upload_filename': '', 'name': 'crypto_asset_1', 'asset_type': 'algorithm', 'material_type': '', 'primitive': '', 'algorithm_family': '', 'nist_quantum_security_level': None, 'crypto_properties': '{\"assetType\": \"algorithm\"}', 'algorithm': '', 'key_size': None, 'not_valid_after': None, 'locations': 'etc/ssl/cert.pem', 'created': '2026-01-01T01:00:00+01:00', 'import_last_seen': '2026-01-01T01:00:00+01:00', 'last_change': '2026-01-01T01:00:00+01:00', 'product': 1, 'branch': None, 'origin_service': None}"
        self._test_api(APITest("db_internal_write", "get", "/api/crypto_assets/1/", None, 200, expected_data))

        expected_data = "{'message': 'No Crypto_Asset matches the given query.'}"
        self._test_api(APITest("db_internal_write", "get", "/api/crypto_assets/2/", None, 404, expected_data))

        expected_data = "{'message': 'Method \"POST\" not allowed.'}"
        self._test_api(APITest("db_internal_write", "post", "/api/crypto_assets/", {}, 405, expected_data))

        expected_data = "{'message': 'Method \"DELETE\" not allowed.'}"
        self._test_api(APITest("db_internal_write", "delete", "/api/crypto_assets/1/", None, 405, expected_data))

        url = "/api/products/1/crypto_assets_bulk_delete/"
        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(APITest("db_internal_read", "post", url, {"crypto_assets": [3]}, 403, expected_data))

        # Asset 2 belongs to another product
        expected_data = "{'message': 'Some crypto assets do not exist or do not belong to the product'}"
        self._test_api(APITest("db_internal_write", "post", url, {"crypto_assets": [2]}, 400, expected_data))

        self._test_api(APITest("db_internal_write", "post", url, {"crypto_assets": [3]}, 204, None))

        # Asset 3 is gone, so asset 1 is not used anymore
        expected_data = f"{{'count': 1, 'next': None, 'previous': None, 'results': [{_item(1, 1)}]}}"
        self._test_api(APITest("db_internal_write", "get", "/api/crypto_assets/", None, 200, expected_data))

        Crypto_Asset.objects.filter(pk=2).update(branch_id=3)
        expected_data = f"{{'count': 1, 'next': None, 'previous': None, 'results': [{_item(2, 2, branch=3)}]}}"
        self._test_api(APITest("db_admin", "get", "/api/crypto_assets/?branch_name=EXTERNAL", None, 200, expected_data))


_PRODUCT_NAMES = {1: "db_product_internal", 2: "db_product_external"}
_PRODUCT_GROUP_NAMES = {1: "db_product_group", 2: ""}


def _item(pk: int, product: int, used_by_names: str = "", branch: int | None = None) -> str:
    branch_name = "db_branch_external" if branch == 3 else ""
    return (
        f"{{'id': {pk}, 'branch_name': '{branch_name}', 'origin_service_name': '', 'used_by_names': '{used_by_names}', "
        f"'product_name': '{_PRODUCT_NAMES[product]}', 'product_group_name': '{_PRODUCT_GROUP_NAMES[product]}', "
        f"'identity_hash': 'hash_{pk}', 'upload_filename': '', 'name': 'crypto_asset_{pk}', 'asset_type': 'algorithm', "
        "'material_type': '', 'primitive': '', 'algorithm_family': '', 'nist_quantum_security_level': None, "
        "'algorithm': '', 'key_size': None, 'not_valid_after': None, 'created': '2026-01-01T01:00:00+01:00', "
        "'import_last_seen': '2026-01-01T01:00:00+01:00', 'last_change': '2026-01-01T01:00:00+01:00', "
        f"'product': {product}, 'branch': {branch}, 'origin_service': None}}"
    )
