import logging
import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import unquote

from rest_framework.exceptions import ValidationError

from application.core.api.serializers_helpers import validate_purl
from application.vex.models import VEX_Document, VEX_Statement
from application.vex.services.vex_engine import apply_vex_statements_after_import
from application.vex.types import CSAF_Status, VEX_Document_Type, VEX_Status

logger = logging.getLogger("secobserve.vex")


@dataclass
class Relationship:
    product_id: str = ""
    component_id: str = ""


@dataclass
class Product_Component:
    product_purl: str = ""
    product_cpe23: str = ""
    component_purl: str = ""


def parse_csaf_data(data: dict) -> None:
    csaf_document = _create_csaf_document(data)

    products: dict[str, str] = {}
    product_tree: dict = data.get("product_tree", {})
    _find_products_in_branches(product_tree.get("branches", []), products)
    _find_products_in_full_product_names(product_tree.get("full_product_names", []), products)
    _find_products_in_relationships(product_tree.get("relationships", []), products)

    relationships: dict[str, Relationship] = _process_relationships(product_tree)
    groups: dict[str, list[str]] = _process_product_groups(product_tree)

    product_purls, vex_statements = _process_vulnerabilities(data, csaf_document, products, relationships, groups)

    apply_vex_statements_after_import(product_purls, vex_statements)


def _create_csaf_document(data: dict) -> VEX_Document:
    namespace = data.get("document", {}).get("publisher", {}).get("namespace")
    if not namespace:
        raise ValidationError("document/publisher/namespace is missing")
    tracking_id = data.get("document", {}).get("tracking", {}).get("id")
    if not tracking_id:
        raise ValidationError("document/tracking/id is missing")
    document_id = f"{namespace}/{tracking_id}"
    version = data.get("document", {}).get("tracking", {}).get("version")
    if not version:
        raise ValidationError("document/tracking/version is missing")
    initial_release_date = data.get("document", {}).get("tracking", {}).get("initial_release_date")
    if not initial_release_date:
        raise ValidationError("document/tracking/initial_release_date is missing")
    current_release_date = data.get("document", {}).get("tracking", {}).get("current_release_date")
    if not current_release_date:
        current_release_date = initial_release_date
    author = data.get("document", {}).get("publisher", {}).get("name")
    if not author:
        raise ValidationError("author is missing")
    role = data.get("document", {}).get("publisher", {}).get("category")

    try:
        csaf_document = VEX_Document.objects.get(document_id=document_id, author=author)
        csaf_document.delete()
    except VEX_Document.DoesNotExist:
        pass
    csaf_document = VEX_Document.objects.create(
        type=VEX_Document_Type.VEX_DOCUMENT_TYPE_CSAF,
        document_id=document_id,
        version=version,
        initial_release_date=initial_release_date,
        current_release_date=current_release_date,
        author=author,
        role=role,
    )

    return csaf_document


def _find_products_in_branches(branches: list, products: dict[str, str]) -> None:
    for branch in branches:
        branches = branch.get("branches")
        if branches:
            _find_products_in_branches(branches, products)
        product = branch.get("product")
        if product:
            _process_product(product, products)


def _find_products_in_full_product_names(full_product_names: list, products: dict[str, str]) -> None:
    for product in full_product_names:
        _process_product(product, products)


def _find_products_in_relationships(relationships: list, products: dict[str, str]) -> None:
    for relationship in relationships:
        full_product_name = relationship.get("full_product_name")
        if full_product_name:
            _process_product(full_product_name, products)


def _process_product(product: dict, products: dict[str, str]) -> None:
    product_id = product.get("product_id")
    identification_helper = product.get("product_identification_helper", {})
    purl = identification_helper.get("purl")
    cpe23 = _get_cpe23(identification_helper.get("cpe") or "")
    if product_id and purl:
        validate_purl(purl)
        products[product_id] = purl
    elif product_id and cpe23:
        products[product_id] = cpe23


def _get_cpe23(cpe: str) -> str:
    # Not validated any further, because vendors like SUSE publish CPEs that don't conform to the specification
    if cpe.startswith("cpe:2.3:"):
        return cpe
    if not cpe.startswith("cpe:/"):
        return ""

    # CPE 2.2 has up to 7 parts: part, vendor, product, version, update, edition and language
    parts = cpe.removeprefix("cpe:/").split(":")
    parts += [""] * (7 - len(parts))
    # The edition can contain the additional attributes of CPE 2.3: ~edition~sw_edition~target_sw~target_hw~other
    editions = parts[5].split("~")[1:] if parts[5].startswith("~") else [parts[5]]
    editions += [""] * (5 - len(editions))

    attributes = [*parts[:5], editions[0], parts[6], *editions[1:5]]
    return "cpe:2.3:" + ":".join(re.sub(r"([^\w.\-])", r"\\\1", unquote(attribute)) or "*" for attribute in attributes)


def _process_relationships(product_tree: dict) -> dict[str, Relationship]:
    relationships: dict[str, Relationship] = {}

    relationship_data = product_tree.get("relationships", [])
    for relationship in relationship_data:
        category = relationship.get("category")
        if category not in [
            "default_component_of",
            "external_component_of",
            "optional_component_of",
        ]:
            continue
        relationship_id = relationship.get("full_product_name", {}).get("product_id")
        product_id = relationship.get("relates_to_product_reference")
        component_id = relationship.get("product_reference")
        if relationship_id and component_id and product_id:
            relationships[relationship_id] = Relationship(component_id=component_id, product_id=product_id)

    return relationships


def _process_product_groups(product_tree: dict) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}

    for product_group in product_tree.get("product_groups", []):
        group_id = product_group.get("group_id")
        if group_id:
            groups[group_id] = product_group.get("product_ids", [])

    return groups


def _process_vulnerabilities(
    data: dict,
    csaf_document: VEX_Document,
    products: dict[str, str],
    relationships: dict[str, Relationship],
    groups: dict[str, list[str]],
) -> tuple[set[str], set[VEX_Statement]]:
    vulnerabilities = data.get("vulnerabilities", [])
    if not vulnerabilities:
        raise ValidationError("CSAF document doesn't contain any vulnerabilities")
    if not isinstance(vulnerabilities, list):
        raise ValidationError("vulnerabilities is not a list")

    product_purls: set[str] = set()
    vex_statements: set[VEX_Statement] = set()
    skipped_product_ids: set[str] = set()

    for vulnerability in vulnerabilities:
        vulnerability_id = vulnerability.get("cve")
        if not vulnerability_id:
            vulnerability_id_data = vulnerability.get("ids")
            if not vulnerability_id_data:
                raise ValidationError("Vulnerability ID is missing")
            vulnerability_id = vulnerability_id_data[0].get("text")
            if not vulnerability_id:
                raise ValidationError("Vulnerability ID is missing")

        product_status = vulnerability.get("product_status")
        if not product_status:
            raise ValidationError("product_status is missing")

        known_affected = _get_product_ids(
            product_status,
            CSAF_Status.CSAF_STATUS_AFFECTED,
            CSAF_Status.CSAF_STATUS_FIRST_AFFECTED,
            CSAF_Status.CSAF_STATUS_LAST_AFFECTED,
        )
        for product_id, product_component in _get_product_components(
            known_affected, products, relationships, skipped_product_ids
        ):
            vex_statement = VEX_Statement(
                document=csaf_document,
                vulnerability_id=vulnerability_id,
                description=_get_description(vulnerability),
                status=VEX_Status.VEX_STATUS_AFFECTED,
                remediation=_get_remediation(vulnerability, product_id, groups),
                product_purl=product_component.product_purl,
                product_cpe23=product_component.product_cpe23,
                component_purl=product_component.component_purl,
            )
            vex_statement.save()
            vex_statements.add(vex_statement)
            product_purls.add(product_component.product_purl)

        known_not_affected = _get_product_ids(product_status, CSAF_Status.CSAF_STATUS_NOT_AFFECTED)
        for product_id, product_component in _get_product_components(
            known_not_affected, products, relationships, skipped_product_ids
        ):
            vex_statement = VEX_Statement(
                document=csaf_document,
                vulnerability_id=vulnerability_id,
                description=_get_description(vulnerability),
                status=VEX_Status.VEX_STATUS_NOT_AFFECTED,
                justification=_get_justification(vulnerability, product_id, groups),
                impact=_get_impact(vulnerability, product_id, groups),
                product_purl=product_component.product_purl,
                product_cpe23=product_component.product_cpe23,
                component_purl=product_component.component_purl,
            )
            vex_statement.save()
            vex_statements.add(vex_statement)
            product_purls.add(product_component.product_purl)

        under_investigation = _get_product_ids(product_status, CSAF_Status.CSAF_STATUS_UNDER_INVESTIGATION)
        for product_id, product_component in _get_product_components(
            under_investigation, products, relationships, skipped_product_ids
        ):
            vex_statement = VEX_Statement(
                document=csaf_document,
                vulnerability_id=vulnerability_id,
                description=_get_description(vulnerability),
                status=VEX_Status.VEX_STATUS_UNDER_INVESTIGATION,
                product_purl=product_component.product_purl,
                product_cpe23=product_component.product_cpe23,
                component_purl=product_component.component_purl,
            )
            vex_statement.save()
            vex_statements.add(vex_statement)
            product_purls.add(product_component.product_purl)

        fixed = _get_product_ids(product_status, CSAF_Status.CSAF_STATUS_FIXED, CSAF_Status.CSAF_STATUS_FIRST_FIXED)
        # Vendors may recommend versions with any other status, even affected ones (CSAF 2.0, 6.1.6), that status wins
        fixed += [
            product_id
            for product_id in _get_product_ids(product_status, CSAF_Status.CSAF_STATUS_RECOMMENDED)
            if product_id not in {*known_affected, *known_not_affected, *under_investigation, *fixed}
        ]
        for product_id, product_component in _get_product_components(
            fixed, products, relationships, skipped_product_ids
        ):
            vex_statement = VEX_Statement(
                document=csaf_document,
                vulnerability_id=vulnerability_id,
                description=_get_description(vulnerability),
                status=VEX_Status.VEX_STATUS_FIXED,
                product_purl=product_component.product_purl,
                product_cpe23=product_component.product_cpe23,
                component_purl=product_component.component_purl,
            )
            vex_statement.save()
            vex_statements.add(vex_statement)
            product_purls.add(product_component.product_purl)

    if skipped_product_ids:
        _handle_skipped_products(csaf_document, skipped_product_ids, vex_statements)

    return product_purls, vex_statements


def _handle_skipped_products(
    csaf_document: VEX_Document, skipped_product_ids: set[str], vex_statements: set[VEX_Statement]
) -> None:
    if not vex_statements:
        raise ValidationError(f"Product or relationship data not found for {min(skipped_product_ids)}")

    logger.warning(
        "CSAF document %s: skipped %s products without PURL or CPE",
        csaf_document.document_id,
        len(skipped_product_ids),
    )


def _get_product_ids(product_status: dict, *statuses: str) -> list[str]:
    # A product can be listed more than once, e.g. as fixed and first_fixed, but shall get only one statement
    return list(dict.fromkeys(product_id for status in statuses for product_id in product_status.get(status, [])))


def _get_product_components(
    product_ids: list[str],
    products: dict[str, str],
    relationships: dict[str, Relationship],
    skipped_product_ids: set[str],
) -> list[tuple[str, Product_Component]]:
    product_components: list[tuple[str, Product_Component]] = []
    for product_id in product_ids:
        product_component = _get_product_component(product_id, products, relationships)
        if product_component:
            product_components.append((product_id, product_component))
        else:
            skipped_product_ids.add(product_id)

    return product_components


def _get_product_component(
    product_id: str, products: dict[str, str], relationships: dict[str, Relationship]
) -> Optional[Product_Component]:
    identifier = products.get(product_id, "")
    # The CPE of a relationship can be the one of its platform, using it would lose the component
    if product_id in relationships and (not identifier or _is_cpe(identifier)):
        relationship = relationships[product_id]
        product_identifier = products.get(relationship.product_id)
        component_purl = products.get(relationship.component_id)
        if not product_identifier or not component_purl or _is_cpe(component_purl):
            return None
        product_component = _get_product(product_identifier)
        product_component.component_purl = component_purl
        return product_component

    return _get_product(identifier) if identifier else None


def _get_product(identifier: str) -> Product_Component:
    if _is_cpe(identifier):
        return Product_Component(product_cpe23=identifier)
    return Product_Component(product_purl=identifier)


def _is_cpe(identifier: str) -> bool:
    return identifier.startswith("cpe:")


def _get_description(vulnerability: dict) -> str:
    notes = vulnerability.get("notes", [])
    for note in notes:
        if note.get("category") == "description":
            return note.get("text", "")

    return ""


def _applies_to_product(item: dict, product_id: str, groups: dict[str, list[str]]) -> bool:
    return product_id in item.get("product_ids", []) or any(
        product_id in groups.get(group_id, []) for group_id in item.get("group_ids", [])
    )


def _get_remediation(vulnerability: dict, product_id: str, groups: dict[str, list[str]]) -> str:
    remediations = vulnerability.get("remediations", [])
    for remediation in remediations:
        if remediation.get("category") == "mitigation":
            if _applies_to_product(remediation, product_id, groups):
                return remediation.get("details", "")

    return ""


def _get_justification(vulnerability: dict, product_id: str, groups: dict[str, list[str]]) -> str:
    flags = vulnerability.get("flags", [])
    for flag in flags:
        if _applies_to_product(flag, product_id, groups):
            return flag.get("label", "")

    return ""


def _get_impact(vulnerability: dict, product_id: str, groups: dict[str, list[str]]) -> str:
    threats = vulnerability.get("threats", [])
    for threat in threats:
        if threat.get("category") == "impact":
            if _applies_to_product(threat, product_id, groups):
                return threat.get("details", "")

    return ""
