from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("commons", "0041_settings_feature_crypto_assets"),
    ]

    operations = [
        migrations.AddField(
            model_name="settings",
            name="feature_automatic_osv_delta_scanning",
            field=models.BooleanField(
                default=False, help_text="Enable hourly OSV scanning of products with changed vulnerabilities"
            ),
        ),
    ]
