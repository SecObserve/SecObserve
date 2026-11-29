from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("access_control", "0022_user_instance_role"),
    ]

    operations = [
        migrations.AddField(
            model_name="api_token_multiple",
            name="api_token_digest",
            field=models.CharField(max_length=64, null=True, unique=True),
        ),
    ]
