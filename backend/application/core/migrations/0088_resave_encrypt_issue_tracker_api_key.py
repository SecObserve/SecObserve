from django.db import migrations


def reencrypt_issue_tracker_api_key(apps, schema_editor):
    from encrypted_model_fields.fields import EncryptedCharField

    field = EncryptedCharField()
    connection = schema_editor.connection

    # Raw SQL to read: the values are still plaintext, the encrypted field can neither filter nor read them
    with connection.cursor() as cursor:
        cursor.execute("SELECT id, issue_tracker_api_key FROM core_product WHERE issue_tracker_api_key <> ''")
        rows = cursor.fetchall()
        for pk, plaintext in rows:
            encrypted = field.get_db_prep_save(plaintext, connection=connection)
            cursor.execute(
                "UPDATE core_product SET issue_tracker_api_key = %s WHERE id = %s",
                [encrypted, pk],
            )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0087_encrypt_issue_tracker_api_key"),
    ]

    operations = [
        migrations.RunPython(
            reencrypt_issue_tracker_api_key,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
