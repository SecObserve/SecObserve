from rest_framework.serializers import ModelSerializer

from application.audit_trail.models import Instance_Audit_Event, Product_Audit_Event


class ProductAuditEventSerializer(ModelSerializer):
    class Meta:
        model = Product_Audit_Event
        fields = "__all__"


class InstanceAuditEventSerializer(ModelSerializer):
    class Meta:
        model = Instance_Audit_Event
        fields = "__all__"
