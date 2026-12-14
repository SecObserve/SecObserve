from typing import Any

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import (
    CASCADE,
    RESTRICT,
    CharField,
    DateTimeField,
    ForeignKey,
    Index,
    IntegerField,
    ManyToManyField,
    Model,
    TextField,
)
from django.utils import timezone

from application.core.models import Branch, Product, Service
from application.crypto_assets.types import (
    Crypto_Asset_Type,
    Crypto_Component_Relation_Type,
    Crypto_Material_Type,
    Crypto_Primitive,
)


class Crypto_Asset(Model):
    identity_hash = CharField(max_length=64)

    product = ForeignKey(Product, related_name="crypto_assets", on_delete=CASCADE)
    branch = ForeignKey(Branch, related_name="crypto_assets", on_delete=CASCADE, null=True)
    origin_service = ForeignKey(Service, related_name="crypto_assets", on_delete=RESTRICT, null=True)
    upload_filename = CharField(max_length=255, blank=True)

    name = CharField(max_length=255)
    asset_type = CharField(max_length=32, choices=Crypto_Asset_Type.TYPE_CHOICES, blank=True)
    material_type = CharField(max_length=32, choices=Crypto_Material_Type.TYPE_CHOICES, blank=True)
    primitive = CharField(max_length=32, choices=Crypto_Primitive.TYPE_CHOICES, blank=True)
    algorithm_family = CharField(max_length=64, blank=True)
    # NIST post-quantum security category, 0 means not quantum-safe
    nist_quantum_security_level = IntegerField(null=True, validators=[MinValueValidator(0), MaxValueValidator(6)])
    crypto_properties = TextField(blank=True)
    algorithm = CharField(max_length=255, blank=True)
    key_size = IntegerField(null=True)
    not_valid_after = DateTimeField(null=True)
    locations = TextField(blank=True)
    related_assets = ManyToManyField("self", symmetrical=False, related_name="used_by", blank=True)

    created = DateTimeField(auto_now_add=True)
    import_last_seen = DateTimeField(default=timezone.now)
    last_change = DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            Index(fields=["name"]),
        ]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)

        self.unsaved_related_assets: list["Crypto_Asset"] = []
        # (relation type, License_Component that provides or uses this asset),
        # typed as Model because crypto_assets must not import licenses
        self.unsaved_component_relations: list[tuple[str, Model]] = []

    def __str__(self) -> str:
        return self.name


class Crypto_Asset_Component_Relation(Model):
    crypto_asset = ForeignKey(Crypto_Asset, related_name="component_relations", on_delete=CASCADE)
    # String reference, licenses and crypto_assets are independent layers
    license_component = ForeignKey(
        "licenses.License_Component", related_name="crypto_asset_relations", on_delete=CASCADE
    )
    relation_type = CharField(max_length=16, choices=Crypto_Component_Relation_Type.TYPE_CHOICES)

    class Meta:
        unique_together = ("crypto_asset", "license_component", "relation_type")
