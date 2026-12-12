import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("access_control", "0024_instance_permission"),
    ]

    operations = [
        migrations.AddField(
            model_name="instance_permission",
            name="authorization_group",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="instance_permissions",
                to="access_control.authorization_group",
            ),
        ),
        migrations.AlterField(
            model_name="instance_permission",
            name="user",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="instance_permissions",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterUniqueTogether(
            name="instance_permission",
            unique_together={("authorization_group", "area"), ("user", "area")},
        ),
        migrations.AddConstraint(
            model_name="instance_permission",
            constraint=models.CheckConstraint(
                condition=models.Q(("authorization_group__isnull", True), ("user__isnull", False))
                | models.Q(("authorization_group__isnull", False), ("user__isnull", True)),
                name="instance_permission_user_xor_authorization_group",
            ),
        ),
    ]
