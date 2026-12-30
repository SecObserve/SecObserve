from typing import Any

from dirtyfields import DirtyFieldsMixin
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import (
    CASCADE,
    DO_NOTHING,
    PROTECT,
    RESTRICT,
    SET_NULL,
    BigIntegerField,
    BooleanField,
    CharField,
    DateTimeField,
    ForeignKey,
    Index,
    IntegerField,
    JSONField,
    Model,
    TextField,
)
from django.utils import timezone
from encrypted_model_fields.fields import EncryptedCharField

from application.access_control.models import User
from application.commons.services.functions import clip_fields
from application.core.models import Branch, Product, Service
from application.import_observations.types import (
    Parser_Source,
    Parser_Type,
    Storage_State,
)


class Parser(Model):
    name = CharField(max_length=255, unique=True)
    type = CharField(max_length=16, choices=Parser_Type.TYPE_CHOICES)
    source = CharField(max_length=16, choices=Parser_Source.SOURCE_CHOICES)
    sbom = BooleanField(default=False)
    module_name = CharField(max_length=255, blank=True)
    class_name = CharField(max_length=255, blank=True)

    class Meta:
        db_table = "core_parser"
        indexes = [
            Index(fields=["name"]),
        ]

    def __str__(self) -> str:
        return self.name


class Api_Configuration(Model, DirtyFieldsMixin):
    product = ForeignKey(Product, on_delete=CASCADE)
    name = CharField(max_length=255)
    parser = ForeignKey(Parser, on_delete=PROTECT)
    base_url = CharField(max_length=255)
    project_key = CharField(max_length=255, blank=True)
    api_key = EncryptedCharField(max_length=255, blank=True)  # nosemgrep
    # We treat EncryptedCharField as a regular CharField
    query = CharField(max_length=255, blank=True)
    basic_auth_enabled = BooleanField(default=False)
    basic_auth_username = CharField(max_length=255, blank=True)
    basic_auth_password = EncryptedCharField(max_length=255, blank=True)  # nosemgrep
    # We treat EncryptedCharField as a regular CharField
    verify_ssl = BooleanField(default=False)
    automatic_import_enabled = BooleanField(default=False)
    automatic_import_branch = ForeignKey(Branch, on_delete=RESTRICT, null=True)
    automatic_import_service = ForeignKey(Service, on_delete=RESTRICT, null=True)
    automatic_import_service_legacy = CharField(max_length=255, blank=True)
    automatic_import_docker_image_name_tag = CharField(max_length=513, blank=True)
    automatic_import_endpoint_url = CharField(max_length=2048, blank=True)
    automatic_import_kubernetes_cluster = CharField(max_length=255, blank=True)

    class Meta:
        unique_together = (
            "product",
            "name",
        )

    def __str__(self) -> str:
        return f"{self.product.name} / {self.name}"


class Vulnerability_Check(Model):
    product = ForeignKey(Product, on_delete=CASCADE)
    branch = ForeignKey(Branch, on_delete=CASCADE, null=True)
    service = ForeignKey(Service, on_delete=CASCADE, null=True)
    filename = CharField(max_length=255, blank=True)
    api_configuration_name = CharField(max_length=255, blank=True)
    scanner = CharField(max_length=255, blank=True)
    first_import = DateTimeField(auto_now_add=True)
    last_import = DateTimeField(auto_now=True)
    last_import_observations_new = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])
    last_import_observations_updated = IntegerField(
        null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)]
    )
    last_import_observations_resolved = IntegerField(
        null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)]
    )
    last_import_licenses_new = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])
    last_import_licenses_updated = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])
    last_import_licenses_deleted = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])
    last_import_crypto_assets_new = IntegerField(
        null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)]
    )
    last_import_crypto_assets_updated = IntegerField(
        null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)]
    )
    last_import_crypto_assets_deleted = IntegerField(
        null=True, validators=[MinValueValidator(0), MaxValueValidator(999999)]
    )

    class Meta:
        unique_together = (
            "product",
            "branch",
            "service",
            "filename",
            "api_configuration_name",
        )

    def save(self, *args: Any, **kwargs: Any) -> None:
        # The scanner is read from the imported file
        clip_fields("import_observations", "Vulnerability_Check", self)
        super().save(*args, **kwargs)


class OSV_Cache(Model):
    osv_id = CharField(max_length=255, unique=True)
    data = TextField()
    modified = DateTimeField()

    def __str__(self) -> str:
        return self.osv_id


class VulnerableCode_Cache(Model):
    purl = CharField(max_length=512, unique=True)
    data = JSONField(default=list)
    last_updated = DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.purl


class Uploaded_File(Model):
    created = DateTimeField(default=timezone.now)
    # The full name is kept for deleted users
    user = ForeignKey(User, on_delete=SET_NULL, null=True, related_name="+")
    user_full_name = CharField(max_length=301, blank=True)
    # No DB constraint and names instead of keys, the records must outlive product, branch and service
    product = ForeignKey(Product, on_delete=DO_NOTHING, db_constraint=False, db_index=False, related_name="+")
    product_name = CharField(max_length=255)
    branch_name = CharField(max_length=255, blank=True)
    service_name = CharField(max_length=255, blank=True)
    filename = CharField(max_length=255)
    scanner = CharField(max_length=255, blank=True)
    size = BigIntegerField()
    sha256 = CharField(max_length=64)
    object_key = CharField(max_length=255)
    # Of the stored file, another bucket may be configured later
    bucket = CharField(max_length=255, blank=True)
    storage_state = CharField(
        max_length=16, choices=Storage_State.STORAGE_STATE_CHOICES, default=Storage_State.STORAGE_STATE_PENDING
    )
    storage_error = CharField(max_length=255, blank=True)

    class Meta:
        indexes = [
            Index(fields=["product", "-created"]),
            Index(fields=["-created"]),
        ]
