from typing import Any

from rest_framework.serializers import (
    BooleanField,
    CharField,
    DateTimeField,
    IntegerField,
    JSONField,
    ModelSerializer,
    Serializer,
    SerializerMethodField,
)

from application.audit_trail.models import Product_Audit_Event


class ProductAuditEventSerializer(ModelSerializer):
    class Meta:
        model = Product_Audit_Event
        fields = "__all__"


class AuditEventSerializer(Serializer):
    # The ids of product and instance events overlap
    id = SerializerMethodField()
    scope = CharField()
    created = DateTimeField()
    user = IntegerField(allow_null=True)
    user_full_name = CharField()
    object_type = CharField()
    object_id = IntegerField()
    object_name = CharField()
    action = CharField()
    changes = JSONField(allow_null=True)
    product = IntegerField(allow_null=True)
    product_name = CharField()
    is_product_group = BooleanField()

    def get_id(self, event: dict[str, Any]) -> str:
        return f"{event['scope']}-{event['id']}"
