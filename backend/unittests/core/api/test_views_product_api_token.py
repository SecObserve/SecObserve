from unittest.mock import patch

from rest_framework.test import APIClient

from application.access_control.models import API_Token_Multiple, User
from application.authorization.services.roles_permissions import Roles
from application.core.models import Product, Product_Member
from unittests.authorization.api.test_authorization import TestAuthorizationBase

TOKEN_USER = "-product-1-rotated-api_token-"


class TestProductApiTokenViewset(TestAuthorizationBase):
    def setUp(self) -> None:
        super().setUp()
        patcher = patch(
            "application.access_control.services.api_token_authentication.APITokenAuthentication.authenticate"
        )
        self.addCleanup(patcher.stop)
        patcher.start().return_value = (User.objects.get(username="db_admin"), None)
        self.client = APIClient()

    def _create(self) -> None:
        response = self.client.post(
            "/api/product_api_tokens/",
            {"product": 1, "role": Roles.Maintainer, "name": "rotated", "expiration_date": None},
            format="json",
        )
        self.assertEqual(201, response.status_code)

    def _revoke(self) -> None:
        token = API_Token_Multiple.objects.get(user__username=TOKEN_USER)
        response = self.client.delete(f"/api/product_api_tokens/{token.pk}/")
        self.assertEqual(204, response.status_code)

    def _memberships(self) -> list[tuple[int, int]]:
        return list(
            Product_Member.objects.filter(user__username=TOKEN_USER)
            .order_by("product_id")
            .values_list("product_id", "role")
        )

    def test_rotate_token_that_owns_another_product(self):
        # A token of product 1 creates product 2, which makes the token user its Owner.
        self._create()
        Product_Member(
            product=Product.objects.get(pk=2), user=User.objects.get(username=TOKEN_USER), role=Roles.Owner
        ).save()

        # First rotation: the membership in product 1 is the oldest one.
        self._revoke()
        self._create()

        # Second rotation: the membership in product 2 is now older than the one in product 1.
        self._revoke()
        self.assertEqual([(2, Roles.Owner)], self._memberships())
        self.assertFalse(User.objects.get(username=TOKEN_USER).is_active)

        self._create()
        self.assertEqual([(1, Roles.Maintainer), (2, Roles.Owner)], self._memberships())

    def test_revoke_token_without_membership_in_its_product(self):
        self._create()
        Product_Member.objects.filter(user__username=TOKEN_USER, product_id=1).delete()
        token = API_Token_Multiple.objects.get(user__username=TOKEN_USER)

        response = self.client.delete(f"/api/product_api_tokens/{token.pk}/")

        self.assertEqual(400, response.status_code)
        self.assertEqual("{'message': 'API token not valid'}", str(response.data))
