from typing import Optional

from rest_framework.serializers import EmailField, ModelSerializer, ValidationError

from application.access_control.queries.user import get_user_by_email
from application.access_control.services.current_user import get_current_user
from application.authorization.services.authorization import get_highest_user_role
from application.authorization.services.roles_permissions import Roles
from application.core.api.serializers_product import NestedProductSerializerSmall
from application.core.models import Product, Product_Invitation
from application.core.queries.product_member import get_product_member
from application.core.services.product_invitation import create_invitation
from application.core.types import Product_Invitation_Status
from application.notifications.services.send_notifications_product_member import (
    send_invitation_notification,
)


class ProductInvitationSerializer(ModelSerializer):
    product_data = NestedProductSerializerSmall(source="product", read_only=True)
    email = EmailField()

    class Meta:
        model = Product_Invitation
        fields = [
            "id",
            "product",
            "email",
            "role",
            "invited_by",
            "created",
            "expires_at",
            "status",
            "product_data",
        ]
        read_only_fields = ["invited_by", "created", "expires_at", "status"]
        # The generated unique validator would hide the message of create_invitation for duplicates
        validators: list = []

    def validate(self, attrs: dict) -> dict:
        self.instance: Product_Invitation
        data_product: Optional[Product] = attrs.get("product")

        current_user = get_current_user()

        if self.instance is None:
            if data_product is None:
                raise ValidationError("Product must be set")
            if attrs.get("email") is None:
                raise ValidationError("Email must be set")

            # An existing user who is not a member yet is added when the invitation is created
            user = get_user_by_email(attrs["email"])
            if user and get_product_member(data_product, user):
                raise ValidationError({"email": "The user with this email address is already a member of the product."})

            highest_user_role = get_highest_user_role(data_product, current_user)
        else:
            if data_product and data_product != self.instance.product:
                raise ValidationError("Product cannot be changed")
            if attrs.get("email") and attrs["email"] != self.instance.email:
                raise ValidationError("Email cannot be changed")

            highest_user_role = get_highest_user_role(self.instance.product, current_user)

        if highest_user_role != Roles.Owner and not (current_user and current_user.is_superuser):
            if attrs.get("role") == Roles.Owner:
                raise ValidationError("You are not permitted to add a member as Owner")

        return attrs

    def create(self, validated_data: dict) -> Product_Invitation:
        invitation = create_invitation(
            product=validated_data["product"],
            email=validated_data["email"],
            role=validated_data["role"],
            invited_by=get_current_user(),
        )
        # An invitation of an existing user is accepted right away, the user gets the member added email instead
        if invitation.status == Product_Invitation_Status.INVITATION_STATUS_PENDING:
            send_invitation_notification(invitation)
        return invitation
