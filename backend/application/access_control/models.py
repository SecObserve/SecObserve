import secrets
import string
from typing import Any

from dirtyfields import DirtyFieldsMixin
from django.contrib.auth.models import AbstractUser
from django.db.models import (
    CASCADE,
    BooleanField,
    CharField,
    CheckConstraint,
    DateField,
    DateTimeField,
    ForeignKey,
    Index,
    IntegerChoices,
    IntegerField,
    ManyToManyField,
    Model,
    Q,
    TextField,
)
from encrypted_model_fields.fields import EncryptedCharField

from application.access_control.types import (
    ListSize,
    MetricsTimespan,
    PackageInfo,
    Theme,
)
from application.authorization.services.roles_permissions import Roles


class RowsPerPageChoices(IntegerChoices):
    TEN = 10
    TWENTYFIVE = 25
    FIFTY = 50
    HUNDRED = 100


class User(AbstractUser, DirtyFieldsMixin):
    full_name = CharField(max_length=301, blank=True)
    is_external = BooleanField(default=False)

    setting_theme = CharField(max_length=6, choices=Theme.THEME_CHOICES, default=Theme.THEME_LIGHT)
    setting_list_size = CharField(max_length=6, choices=ListSize.LIST_SIZE_CHOICES, default=ListSize.LIST_SIZE_MEDIUM)
    setting_package_info_preference = CharField(
        max_length=20,
        choices=PackageInfo.PACKAGE_INFO_PREFERENCE_CHOICES,
        default=PackageInfo.PACKAGE_INFO_PREFERENCE_DEPS_DEV,
    )
    setting_metrics_timespan = CharField(
        max_length=8, choices=MetricsTimespan.METRICS_TIMESPAN_CHOICES, default=MetricsTimespan.METRICS_TIMESPAN_7_DAYS
    )
    setting_rows_per_page = IntegerField(choices=RowsPerPageChoices, default=25)
    setting_hidden_observation_columns = CharField(max_length=1024, blank=True)

    oidc_groups_hash = CharField(max_length=64, blank=True)
    is_oidc_user = BooleanField(default=False)
    is_service_account = BooleanField(default=False)
    instance_role = IntegerField(null=True, blank=True)

    notification_ms_teams_webhook = TextField(max_length=2048, blank=True)
    notification_slack_webhook = TextField(max_length=2048, blank=True)

    notification_email_active = BooleanField(default=True)
    notification_ms_teams_active = BooleanField(default=False)
    notification_slack_active = BooleanField(default=False)

    @property
    def can_access_all_products(self) -> bool:
        # The Upload role can only import, it must not see any data
        return self.is_superuser or self.instance_role not in (None, Roles.Upload)

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.first_name and self.last_name:
            self.full_name = f"{self.first_name} {self.last_name}"
        elif self.first_name:
            self.full_name = self.first_name
        elif self.last_name:
            self.full_name = self.last_name
        elif not self.full_name:
            self.full_name = self.username

        super().save(*args, **kwargs)


class Authorization_Group(Model, DirtyFieldsMixin):
    name = CharField(max_length=255, unique=True)
    oidc_group = CharField(max_length=255, blank=True)
    users: ManyToManyField = ManyToManyField(
        User,
        through="Authorization_Group_Member",
        related_name="authorization_groups",
        blank=True,
    )

    class Meta:
        verbose_name = "Authorization Group"
        verbose_name_plural = "Authorization Groups"
        indexes = [
            Index(fields=["oidc_group"]),
        ]

    def __str__(self) -> str:
        return self.name


class Authorization_Group_Member(Model, DirtyFieldsMixin):
    authorization_group = ForeignKey(Authorization_Group, on_delete=CASCADE)
    user = ForeignKey(User, on_delete=CASCADE)
    is_manager = BooleanField(default=False)

    class Meta:
        unique_together = (
            "authorization_group",
            "user",
        )

    def __str__(self) -> str:
        return f"{self.authorization_group} / {self.user}"


class JWT_Secret(Model):
    secret = EncryptedCharField(max_length=255)

    class Meta:
        verbose_name = "JWT secret"

    def save(self, *args: Any, **kwargs: Any) -> None:
        """
        Save object to the database. Removes all other entries if there
        are any and create a new secret if none is given.
        """
        self.__class__.objects.exclude(id=self.pk).delete()
        if not self.secret:
            self.secret = self.create_secret()
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "JWT_Secret":
        try:
            jwt_secret = cls.objects.get()
            if not jwt_secret.secret:
                jwt_secret.secret = cls.create_secret()
                jwt_secret.save()
            return jwt_secret
        except cls.DoesNotExist:
            new_jwt_secret = cls()
            new_jwt_secret.save()
            return new_jwt_secret

    @classmethod
    def create_secret(cls) -> str:
        alphabet = string.ascii_letters + string.digits
        secret = "".join(secrets.choice(alphabet) for i in range(32))
        return secret


class API_Token(Model):
    user = ForeignKey(User, on_delete=CASCADE)
    name = CharField(max_length=32, default="default")
    api_token_hash = CharField(max_length=255)
    expiration_date = DateField(null=True)

    class Meta:
        verbose_name = "API token"
        verbose_name_plural = "API token"
        unique_together = (
            "user",
            "name",
        )


class API_Token_Multiple(Model):
    user = ForeignKey(User, on_delete=CASCADE)
    name = CharField(max_length=32, default="default")
    api_token_hash = CharField(max_length=255)
    # SHA-256 of the token to look it up, not set for tokens that have not been used since the field was introduced
    api_token_digest = CharField(max_length=64, null=True, unique=True)
    expiration_date = DateField(null=True)
    # Not set for tokens that have been created before the field was introduced
    created = DateTimeField(auto_now_add=True, null=True)
    last_used = DateTimeField(null=True)

    class Meta:
        verbose_name = "API token"
        verbose_name_plural = "API token"
        unique_together = (
            "user",
            "name",
        )


class Instance_Permission(Model, DirtyFieldsMixin):
    user = ForeignKey(User, on_delete=CASCADE, related_name="instance_permissions", null=True)
    authorization_group = ForeignKey(
        Authorization_Group, on_delete=CASCADE, related_name="instance_permissions", null=True
    )
    area = IntegerField()
    role = IntegerField()

    class Meta:
        verbose_name = "Instance permission"
        verbose_name_plural = "Instance permissions"
        unique_together = (
            ("user", "area"),
            ("authorization_group", "area"),
        )
        constraints = [
            CheckConstraint(
                condition=Q(user__isnull=False, authorization_group__isnull=True)
                | Q(user__isnull=True, authorization_group__isnull=False),
                name="instance_permission_user_xor_authorization_group",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user or self.authorization_group} / {self.area} / {self.role}"
