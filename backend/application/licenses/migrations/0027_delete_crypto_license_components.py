from django.db import migrations


def delete_crypto_license_components(apps, schema_editor):
    # Cryptographic assets are stored as Crypto_Asset now, they are recreated with the next import
    License_Component = apps.get_model("licenses", "License_Component")
    License_Component.objects.filter(component_type="Cryptographic asset").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("licenses", "0026_license_scancode_choosealicense_fields"),
    ]

    operations = [
        migrations.RunPython(delete_crypto_license_components, migrations.RunPython.noop),
    ]
