# Generated manually, following the style of the Django generated migrations.
# The environment variable OIDC_LOGIN_RESTRICTION_GROUPS overrides this setting and locks it.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("commons", "0034_settings_branch_housekeeping_automatic_scans_keep_active"),
    ]

    operations = [
        migrations.AddField(
            model_name="settings",
            name="oidc_login_restriction_groups",
            field=models.CharField(
                blank=True,
                default="",
                help_text="Comma separated list of OIDC group names allowed to log in, "
                "empty means no restriction; overridden by the environment variable of the same name",
                max_length=1024,
            ),
        ),
    ]
