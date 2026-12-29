from datetime import datetime, timezone

from application.access_control.models import API_Token_Multiple, User
from unittests.authorization.api.test_authorization import (
    APITest,
    TestAuthorizationBase,
)


class TestAuthorizationApiTokens(TestAuthorizationBase):
    def test_authorization_api_tokens(self):
        expected_data = "{'count': 1, 'next': None, 'previous': None, 'results': [{'id': 1, 'name': 'default', 'user': 5, 'username': '-product-2-api_token-', 'product': 2, 'product_group': None, 'expiration_date': None, 'created': None, 'last_used': None}]}"
        self._test_api(
            APITest(
                "db_admin",
                "get",
                "/api/api_tokens/",
                None,
                200,
                expected_data,
            )
        )

        db_internal_write = User.objects.get(username="db_internal_write")
        API_Token_Multiple(user=db_internal_write, api_token_hash="hash").save()
        API_Token_Multiple.objects.filter(user=db_internal_write).update(
            created=datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
            last_used=datetime(2026, 1, 3, 3, 4, 5, tzinfo=timezone.utc),
        )

        expected_data = "{'count': 1, 'next': None, 'previous': None, 'results': [{'id': 2, 'name': 'default', 'user': 2, 'username': 'db_internal_write', 'product': None, 'product_group': None, 'expiration_date': None, 'created': '2026-01-02T04:04:05+01:00', 'last_used': '2026-01-03T04:04:05+01:00'}]}"
        self._test_api(
            APITest(
                "db_internal_write",
                "get",
                "/api/api_tokens/",
                None,
                200,
                expected_data,
                no_second_user=True,
            )
        )

        expected_data = "{'count': 0, 'next': None, 'previous': None, 'results': []}"
        self._test_api(
            APITest(
                "db_internal_read",
                "get",
                "/api/api_tokens/",
                None,
                200,
                expected_data,
                no_second_user=True,
            )
        )
