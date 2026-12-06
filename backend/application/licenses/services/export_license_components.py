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
from application.core.models import Product
from application.licenses.models import License_Component

COLUMNS = [
    ExportColumn("ID", "id", 10),
    ExportColumn("License component URL", "license_component_url", 20),
    ExportColumn("Product group", "product__product_group__name", 25),
    ExportColumn("Product", "product__name", 25),
    ExportColumn("Product URL", "product_url", 20),
    ExportColumn("Branch / Version", "branch__name", 20),
    ExportColumn("Service", "origin_service__name", 20),
    ExportColumn("Upload filename", "upload_filename", 20),
    ExportColumn("Component", "component_name_version", 30),
    ExportColumn("Component name", "component_name", 20),
    ExportColumn("Component version", "component_version", 14),
    ExportColumn("Component type", "component_type", 14),
    ExportColumn("Component PURL", "component_purl", 30),
    ExportColumn("Component ecosystem", "component_purl_type", 12),
    ExportColumn("Component CPE", "component_cpe", 20),
    ExportColumn("Component dependencies", "component_dependencies", 30),
    ExportColumn("Component CycloneDX BOM link", "component_cyclonedx_bom_link", 30),
    ExportColumn("Component URL", "component_url", 30),
    ExportColumn("Component copyright", "component_copyright", 30),
    ExportColumn("Imported declared license name", "imported_declared_license_name", 20),
    ExportColumn("Imported declared SPDX license", "imported_declared_spdx_license__spdx_id", 20),
    ExportColumn("Imported declared license expression", "imported_declared_license_expression", 20),
    ExportColumn("Imported declared non-SPDX license", "imported_declared_non_spdx_license", 20),
    ExportColumn("Imported declared multiple licenses", "imported_declared_multiple_licenses", 20),
    ExportColumn("Imported concluded license name", "imported_concluded_license_name", 20),
    ExportColumn("Imported concluded SPDX license", "imported_concluded_spdx_license__spdx_id", 20),
    ExportColumn("Imported concluded license expression", "imported_concluded_license_expression", 20),
    ExportColumn("Imported concluded non-SPDX license", "imported_concluded_non_spdx_license", 20),
    ExportColumn("Imported concluded multiple licenses", "imported_concluded_multiple_licenses", 20),
    ExportColumn("Manual concluded license name", "manual_concluded_license_name", 20),
    ExportColumn("Manual concluded SPDX license", "manual_concluded_spdx_license__spdx_id", 20),
    ExportColumn("Manual concluded license expression", "manual_concluded_license_expression", 20),
    ExportColumn("Manual concluded non-SPDX license", "manual_concluded_non_spdx_license", 20),
    ExportColumn("Manual concluded comment", "manual_concluded_comment", 30),
    ExportColumn("Effective license name", "effective_license_name", 20),
    ExportColumn("Effective SPDX license", "effective_spdx_license__spdx_id", 20),
    ExportColumn("Effective license expression", "effective_license_expression", 20),
    ExportColumn("Effective non-SPDX license", "effective_non_spdx_license", 20),
    ExportColumn("Effective multiple licenses", "effective_multiple_licenses", 20),
    ExportColumn("Evaluation result", "evaluation_result", 14),
    ExportColumn("Numerical evaluation result", "numerical_evaluation_result", 10),
    ExportColumn("Created", "created", 20),
    ExportColumn("Last seen", "import_last_seen", 20),
    ExportColumn("Last change", "last_change", 20),
]
# Alphabetical, so a new column has an obvious place
COLUMNS.sort(key=lambda column: column.header.casefold())

# Model fields that are deliberately not exported
EXCLUDED_FIELDS = ["identity_hash", "component"]


def export_license_components_excel(product: Product) -> Workbook:
    return export_license_components_excel_queryset(_get_license_components(product))


def export_license_components_csv(product: Product) -> FileResponse:
    return export_license_components_csv_queryset(_get_license_components(product))


def export_license_components_excel_queryset(
    license_components: QuerySet, fields: Optional[list[str]] = None
) -> Workbook:
    columns = select_columns(COLUMNS, fields)
    return export_excel_columns(_get_rows(license_components, columns), "License Components", columns)


def export_license_components_csv_queryset(
    license_components: QuerySet, fields: Optional[list[str]] = None
) -> FileResponse:
    columns = select_columns(COLUMNS, fields)
    return csv_response(_get_rows(license_components, columns), columns, "license_observations.csv")


def _get_rows(license_components: QuerySet, columns: list[ExportColumn]) -> Iterator[tuple]:
    base_url_frontend = get_base_url_frontend()
    license_components = license_components.annotate(
        license_component_url=frontend_url(base_url_frontend, "license_components", "pk"),
        product_url=frontend_url(base_url_frontend, "products", "product_id"),
    )
    # One query with joins instead of loading the related objects row by row
    return license_components.values_list(*[column.field for column in columns]).iterator(chunk_size=2000)


def _get_license_components(product: Product) -> QuerySet:
    if product.is_product_group:
        license_components = License_Component.objects.filter(product__product_group=product)
    else:
        license_components = License_Component.objects.filter(product=product)

    return license_components.order_by(
        "numerical_evaluation_result", "effective_license_name", "component_name_version", "id"
    )
