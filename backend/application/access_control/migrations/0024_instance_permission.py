import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("access_control", "0023_api_token_multiple_api_token_digest"),
    ]

    operations = [
        migrations.CreateModel(
            name="Instance_Permission",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("area", models.IntegerField()),
                ("role", models.IntegerField()),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="instance_permissions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Instance permission",
                "verbose_name_plural": "Instance permissions",
                "unique_together": {("user", "area")},
            },
        ),
    ]
