from typing import Any

from django.db import migrations


def backfill_api_token_created(apps: Any, schema_editor: Any) -> None:  # pylint: disable=unused-argument
    API_Token_Multiple = apps.get_model("access_control", "API_Token_Multiple")

    # Product API tokens are recorded in the product audit trail, API tokens of users in the instance audit trail
    for model_name in ("Product_Audit_Event", "Instance_Audit_Event"):
        events = apps.get_model("audit_trail", model_name).objects.filter(object_type="API token", action="Created")
        for object_id, created in events.order_by("created").values_list("object_id", "created"):
            API_Token_Multiple.objects.filter(pk=object_id).update(created=created)


class Migration(migrations.Migration):

    dependencies = [
        ("audit_trail", "0004_uploaded_file_object_type"),
        ("access_control", "0026_api_token_multiple_created_last_used"),
    ]

    operations = [
        migrations.RunPython(backfill_api_token_created, migrations.RunPython.noop),
    ]
