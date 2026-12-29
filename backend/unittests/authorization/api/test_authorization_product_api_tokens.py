from datetime import datetime, timezone

from application.access_control.models import API_Token_Multiple
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)


class TestAuthorizationProductApiTokens(TestAuthorizationBase):
    def test_authorization_product_api_tokens(self):
        expected_data = "{'results': [{'id': 1, 'product': 2, 'role': 2, 'name': 'default', 'expiration_date': None, 'created': None, 'last_used': None}]}"
        self._test_api(
            APITest(
                "db_admin",
                "get",
                "/api/product_api_tokens/?product=2",
                None,
                200,
                expected_data,
            )
        )

        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/product_api_tokens/?product=2",
                None,
                403,
                None,
            )
        )

        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(
            APITest(
                "db_external",
                "post",
                "/api/product_api_tokens/",
                {"product": 1, "role": 2, "name": "api_token_name", "expiration_date": None},
                403,
                expected_data,
            )
        )

        self._test_api(
            APITest(
                "db_internal_write",
                "post",
                "/api/product_api_tokens/",
                {"product": 1, "role": 2, "name": "api_token_name", "expiration_date": None},
                201,
                None,
            )
        )

        API_Token_Multiple.objects.filter(pk=2).update(
            created=datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
            last_used=datetime(2026, 1, 3, 3, 4, 5, tzinfo=timezone.utc),
        )
        expected_data = "{'results': [{'id': 2, 'product': 1, 'role': 2, 'name': 'api_token_name', 'expiration_date': None, 'created': '2026-01-02T04:04:05+01:00', 'last_used': '2026-01-03T04:04:05+01:00'}]}"
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/product_api_tokens/?product=1",
                None,
                200,
                expected_data,
            )
        )

        expected_data = "{'message': 'You do not have permission to perform this action.'}"
        self._test_api(
            APITest(
                "db_external",
                "delete",
                "/api/product_api_tokens/2/",
                None,
                403,
                expected_data,
            )
        )
        self._test_api(
            APITest(
                "db_internal_write",
                "delete",
                "/api/product_api_tokens/2/",
                None,
                204,
                None,
            )
        )
