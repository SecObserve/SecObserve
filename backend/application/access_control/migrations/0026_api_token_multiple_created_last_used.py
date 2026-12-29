from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("access_control", "0025_instance_permission_authorization_group"),
    ]

    operations = [
        # Added without auto_now_add first, otherwise existing tokens would get the time of the migration
        migrations.AddField(
            model_name="api_token_multiple",
            name="created",
            field=models.DateTimeField(null=True),
        ),
        migrations.AlterField(
            model_name="api_token_multiple",
            name="created",
            field=models.DateTimeField(auto_now_add=True, null=True),
        ),
        migrations.AddField(
            model_name="api_token_multiple",
            name="last_used",
            field=models.DateTimeField(null=True),
        ),
    ]
