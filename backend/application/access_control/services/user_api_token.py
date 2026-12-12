import hashlib
import re
import secrets
import string
from datetime import date
from typing import Optional

from argon2 import PasswordHasher
from argon2.profiles import RFC_9106_LOW_MEMORY
from rest_framework.exceptions import ValidationError

from application.access_control.models import API_Token_Multiple, User


def create_user_api_token(user: User, name: str, expiration_date: date) -> str:
    try:
        API_Token_Multiple.objects.get(user=user, name=name)
        raise ValidationError("API token with this name already exists.")
    except API_Token_Multiple.DoesNotExist:
        pass

    api_token, api_token_hash = generate_api_token_hash()

    API_Token_Multiple(
        user=user,
        name=name,
        api_token_hash=api_token_hash,
        api_token_digest=get_api_token_digest(api_token),
        expiration_date=expiration_date,
    ).save()

    return api_token


def revoke_user_api_token(user: User, name: str) -> None:
    try:
        api_token = API_Token_Multiple.objects.get(user=user, name=name)
        api_token.delete()
    except API_Token_Multiple.DoesNotExist:
        pass


def generate_api_token_hash() -> tuple[str, str]:
    alphabet = string.ascii_letters + string.digits
    api_token = "".join(secrets.choice(alphabet) for i in range(32))
    api_token = f"api_token_{api_token}"

    ph = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)
    api_token_hash = ph.hash(api_token)

    return api_token, api_token_hash


def get_api_token_digest(api_token: str) -> str:
    # A slow hash is not needed to protect the digest, because API tokens are long random strings
    return hashlib.sha256(api_token.encode("UTF-8")).hexdigest()


def get_product_id_from_api_token_user_name(username: str) -> Optional[int]:
    # The token belongs to the product in its user name. The token user can be a member
    # of other products too: a product created with the token makes it the Owner.
    match = re.match("-product-(\\d+)(-.*)?-api_token-", username)
    return int(match.group(1)) if match else None
