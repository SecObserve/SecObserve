# Generated manually, following the style of the Django generated migrations.

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):

    dependencies = [
        ("access_control", "0023_api_token_multiple_api_token_digest"),
        ("core", "0106_alter_observation_log_rejection_remark"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Product_Invitation",
            fields=[
                (
                    "id",
                    models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID"),
                ),
                ("email", models.CharField(max_length=254)),
                (
                    "role",
                    models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)]),
                ),
                (
                    "invited_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=models.deletion.SET_NULL,
                        related_name="product_invitations_invited_by",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("expires_at", models.DateTimeField()),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("Pending", "Pending"),
                            ("Accepted", "Accepted"),
                            ("Expired", "Expired"),
                            ("Revoked", "Revoked"),
                        ],
                        default="Pending",
                        max_length=16,
                    ),
                ),
                (
                    "product",
                    models.ForeignKey(
                        on_delete=models.deletion.CASCADE,
                        related_name="invitations",
                        to="core.product",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        condition=Q(status="Pending"),
                        fields=("product", "email"),
                        name="unique_pending_invitation_per_product_email",
                    ),
                ],
            },
        ),
    ]
