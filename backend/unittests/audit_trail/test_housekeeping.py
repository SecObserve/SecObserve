from datetime import timedelta

from django.utils import timezone

from application.audit_trail.models import Instance_Audit_Event, Product_Audit_Event
from application.audit_trail.services.audit_trail import delete_old_audit_events
from application.commons.models import Settings
from unittests.base_test_case import BaseTestCase


class TestDeleteOldAuditEvents(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        # Saving the settings records an audit event, so it happens before the events are cleared
        Settings.load().save()
        Product_Audit_Event.objects.all().delete()
        Instance_Audit_Event.objects.all().delete()

        old = timezone.now() - timedelta(days=12 * 31 + 1)
        recent = timezone.now() - timedelta(days=12 * 31 - 1)
        for created, name in ((old, "old"), (recent, "recent")):
            values = {
                "created": created,
                "object_type": "Product",
                "object_id": 1,
                "object_name": name,
                "action": "Changed",
            }
            # The product has no DB constraint, it doesn't need to exist
            Product_Audit_Event.objects.create(product_id=1, product_name="product", **values)
            Instance_Audit_Event.objects.create(**values)

    def test_delete_old_audit_events(self) -> None:
        Settings.objects.update(audit_trail_retention_months=12)

        self.assertEqual(2, delete_old_audit_events())

        self.assertEqual(["recent"], list(Product_Audit_Event.objects.values_list("object_name", flat=True)))
        self.assertEqual(["recent"], list(Instance_Audit_Event.objects.values_list("object_name", flat=True)))

    def test_delete_old_audit_events_keep_forever(self) -> None:
        Settings.objects.update(audit_trail_retention_months=0)

        self.assertEqual(0, delete_old_audit_events())

        self.assertEqual(2, Product_Audit_Event.objects.count())
        self.assertEqual(2, Instance_Audit_Event.objects.count())
