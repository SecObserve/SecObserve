import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("import_observations", "0019_vulnerability_check_crypto_assets"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Uploaded_File",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(default=django.utils.timezone.now)),
                ("user_full_name", models.CharField(blank=True, max_length=301)),
                ("product_name", models.CharField(max_length=255)),
                ("branch_name", models.CharField(blank=True, max_length=255)),
                ("service_name", models.CharField(blank=True, max_length=255)),
                ("filename", models.CharField(max_length=255)),
                ("scanner", models.CharField(blank=True, max_length=255)),
                ("size", models.BigIntegerField()),
                ("sha256", models.CharField(max_length=64)),
                ("object_key", models.CharField(max_length=255)),
                ("bucket", models.CharField(blank=True, max_length=255)),
                (
                    "storage_state",
                    models.CharField(
                        choices=[
                            ("Pending", "Pending"),
                            ("Stored", "Stored"),
                            ("Local", "Local"),
                            ("Failed", "Failed"),
                        ],
                        default="Pending",
                        max_length=16,
                    ),
                ),
                ("storage_error", models.CharField(blank=True, max_length=255)),
                (
                    "product",
                    models.ForeignKey(
                        db_constraint=False,
                        db_index=False,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="core.product",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "indexes": [
                    models.Index(fields=["product", "-created"], name="import_obse_product_2fc5fe_idx"),
                    models.Index(fields=["-created"], name="import_obse_created_9b04f1_idx"),
                ],
            },
        ),
    ]
