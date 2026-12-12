from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("commons", "0039_settings_audit_trail_retention_months"),
    ]

    operations = [
        migrations.AddField(
            model_name="settings",
            name="feature_email_invitations",
            field=models.BooleanField(default=False, help_text="Enable email invitations"),
        ),
    ]
