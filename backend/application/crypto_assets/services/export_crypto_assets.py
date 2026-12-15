from collections import defaultdict
from itertools import batched
from typing import Iterator, Optional

from django.db.models.query import QuerySet
from django.http import FileResponse
from openpyxl import Workbook

from application.commons.services.export import (
    ExportColumn,
    csv_response,
    export_excel_columns,
    frontend_url,
    select_columns,
)
from application.commons.services.functions import get_base_url_frontend
from application.crypto_assets.models import Crypto_Asset_Component_Relation
from application.crypto_assets.types import Crypto_Component_Relation_Type

CHUNK_SIZE = 2000

# Columns that are filled from the component relations, there is no portable string aggregation in the database
RELATION_FIELDS = {
    "provided_by_components": Crypto_Component_Relation_Type.TYPE_PROVIDES,
    "used_by_components": Crypto_Component_Relation_Type.TYPE_USES,
}

COLUMNS = [
    ExportColumn("ID", "id", 10),
    ExportColumn("Crypto asset URL", "crypto_asset_url", 20),
    ExportColumn("Product group", "product__product_group__name", 25),
    ExportColumn("Product", "product__name", 25),
    ExportColumn("Product URL", "product_url", 20),
    ExportColumn("Branch / Version", "branch__name", 20),
    ExportColumn("Service", "origin_service__name", 20),
    ExportColumn("Upload filename", "upload_filename", 20),
    ExportColumn("Name", "name", 30),
    ExportColumn("Asset type", "asset_type", 14),
    ExportColumn("Material type", "material_type", 14),
    ExportColumn("Primitive", "primitive", 14),
    ExportColumn("Algorithm", "algorithm", 20),
    ExportColumn("Algorithm family", "algorithm_family", 20),
    ExportColumn("Key size", "key_size", 10),
    ExportColumn("NIST quantum security level", "nist_quantum_security_level", 10),
    ExportColumn("Crypto properties", "crypto_properties", 30),
    ExportColumn("Not valid after", "not_valid_after", 20),
    ExportColumn("Locations", "locations", 30),
    ExportColumn("Provided by components", "provided_by_components", 30),
    ExportColumn("Used by components", "used_by_components", 30),
    ExportColumn("Created", "created", 20),
    ExportColumn("Last seen", "import_last_seen", 20),
    ExportColumn("Last change", "last_change", 20),
]
# Alphabetical, so a new column has an obvious place
COLUMNS.sort(key=lambda column: column.header.casefold())

# Model fields that are deliberately not exported
EXCLUDED_FIELDS = ["identity_hash"]


def export_crypto_assets_excel(crypto_assets: QuerySet, fields: Optional[list[str]] = None) -> Workbook:
    columns = select_columns(COLUMNS, fields)
    return export_excel_columns(_get_rows(crypto_assets, columns), "Crypto Assets", columns)


def export_crypto_assets_csv(crypto_assets: QuerySet, fields: Optional[list[str]] = None) -> FileResponse:
    columns = select_columns(COLUMNS, fields)
    return csv_response(_get_rows(crypto_assets, columns), columns, "crypto_assets.csv")


def _get_rows(crypto_assets: QuerySet, columns: list[ExportColumn]) -> Iterator[tuple]:
    base_url_frontend = get_base_url_frontend()
    crypto_assets = crypto_assets.annotate(
        crypto_asset_url=frontend_url(base_url_frontend, "crypto_assets", "pk"),
        product_url=frontend_url(base_url_frontend, "products", "product_id"),
    )
    query_fields = [column.field for column in columns if column.field not in RELATION_FIELDS]
    # Index 0 of each row is the pk
    positions = {field: index for index, field in enumerate(query_fields, start=1)}
    # One query with joins instead of loading the related objects row by row
    rows = crypto_assets.values_list("pk", *query_fields).iterator(chunk_size=CHUNK_SIZE)

    for chunk in batched(rows, CHUNK_SIZE):
        relations = _get_relations([row[0] for row in chunk]) if len(query_fields) < len(columns) else {}
        for row in chunk:
            yield tuple(
                (
                    relations.get((row[0], RELATION_FIELDS[column.field]), "")
                    if column.field in RELATION_FIELDS
                    else row[positions[column.field]]
                )
                for column in columns
            )


def _get_relations(crypto_asset_ids: list[int]) -> dict[tuple[int, str], str]:
    component_names: dict[tuple[int, str], list[str]] = defaultdict(list)
    for crypto_asset_id, relation_type, component_name_version in (
        Crypto_Asset_Component_Relation.objects.filter(crypto_asset_id__in=crypto_asset_ids)
        .order_by("license_component__component_name_version")
        .values_list("crypto_asset_id", "relation_type", "license_component__component_name_version")
    ):
        component_names[(crypto_asset_id, relation_type)].append(component_name_version)
    return {key: ", ".join(names) for key, names in component_names.items()}
