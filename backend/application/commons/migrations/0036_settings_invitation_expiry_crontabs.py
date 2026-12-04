# Generated manually, following the style of the Django generated migrations.
# Crontab settings for the periodic expiration of product invitations.

import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("commons", "0035_settings_rule_refresh_cycle_days"),
    ]

    operations = [
        migrations.AddField(
            model_name="settings",
            name="invitation_expiry_crontab_minute",
            field=models.IntegerField(
                default=0,
                help_text="Minute crontab expression for expiring product invitations",
                validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(59)],
            ),
        ),
        migrations.AddField(
            model_name="settings",
            name="invitation_expiry_crontab_hour",
            field=models.IntegerField(
                default=3,
                help_text="Hour crontab expression for expiring product invitations (UTC)",
                validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(23)],
            ),
        ),
    ]
