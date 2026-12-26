import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("commons", "0042_settings_feature_automatic_osv_delta_scanning"),
    ]

    operations = [
        migrations.AddField(
            model_name="settings",
            name="feature_uploaded_file_archive",
            field=models.BooleanField(
                default=False, help_text="Keep the original files of uploads in the object storage"
            ),
        ),
        migrations.AddField(
            model_name="settings",
            name="uploaded_file_retention_months",
            field=models.IntegerField(
                default=0,
                help_text="Months before uploaded files are deleted from the archive, 0 means keep forever",
                validators=[
                    django.core.validators.MinValueValidator(0),
                    django.core.validators.MaxValueValidator(1200),
                ],
            ),
        ),
        migrations.AddField(
            model_name="settings",
            name="uploaded_file_local_copy_days",
            field=models.IntegerField(
                default=7,
                help_text="Days an uploaded file is kept locally and its transfer is retried while the storage fails",
                validators=[
                    django.core.validators.MinValueValidator(1),
                    django.core.validators.MaxValueValidator(99),
                ],
            ),
        ),
    ]
