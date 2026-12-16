from django.db import migrations


def encrypt_empty_issue_tracker_api_key(apps, schema_editor):
    from encrypted_model_fields.fields import EncryptedCharField

    # 0088 left empty keys as plaintext '', which django-encrypted-model-fields >= 0.8 cannot read
    encrypted = EncryptedCharField().get_db_prep_save("", connection=schema_editor.connection)
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "UPDATE core_product SET issue_tracker_api_key = %s WHERE issue_tracker_api_key = ''",
            [encrypted],
        )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0107_product_invitation"),
    ]

    operations = [
        migrations.RunPython(
            encrypt_empty_issue_tracker_api_key,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
