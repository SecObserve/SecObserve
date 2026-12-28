import re
from typing import Any, Optional

from packageurl import PackageURL

from application.access_control.services.current_user import get_current_user
from application.commons.models import Settings
from application.core.models import Branch, Observation, Product
from application.core.services.observation import (
    get_current_status,
    get_current_vex_justification,
    get_current_vex_remediations,
    get_field_values,
)
from application.core.services.observation_log import create_observation_log
from application.core.services.risk_acceptance_expiry import (
    calculate_risk_acceptance_expiry_date,
)
from application.core.types import Assessment_Status, Observation_Log_Comment, Status
from application.issue_tracker.services.issue_tracker import (
    push_observation_to_issue_tracker,
)
from application.vex.models import VEX_Statement
from application.vex.types import VEX_Status


class VEX_Engine:
    def __init__(self, product: Product, branch: Optional[Branch]):
        settings = Settings.load()
        if not settings.feature_vex:
            return

        self.product = product
        self.branch = branch
        self.vex_statements: list[VEX_Statement] = []
        # Many observations of an import share a component, the VEX statements are read once per component
        self.bom_vex_statements: dict[str, list[VEX_Statement]] = {}
        self.component_vex_statements: dict[str, list[VEX_Statement]] = {}

        product_purl = branch.purl if branch and branch.purl else product.purl
        search_purl = _get_search_purl(product_purl) if product_purl else None
        if search_purl:
            self.vex_statements += VEX_Statement.objects.filter(product_purl__startswith=search_purl)

        product_cpe23 = branch.cpe23 if branch and branch.cpe23 else product.cpe23
        if product_cpe23:
            self.vex_statements += VEX_Statement.objects.filter(
                product_cpe23__startswith=_get_search_cpe23(product_cpe23)
            )

        # The first match is applied, the newest statement shall win like in apply_vex_statements_after_import
        self.vex_statements.sort(key=lambda vex_statement: vex_statement.pk, reverse=True)

    def apply_vex_statements_for_observation(self, observation: Observation) -> None:
        settings = Settings.load()
        if not settings.feature_vex:
            return

        values_before = get_field_values(observation)
        previous_vex_statement = observation.vex_statement if observation.vex_statement else None
        observation.vex_statement = None

        vex_statement_found = False
        if observation.origin_component_cyclonedx_bom_link:
            bom_vex_statements = self._get_bom_vex_statements(observation.origin_component_cyclonedx_bom_link)
            for bom_vex_statement in bom_vex_statements:
                vex_statement_found = _apply_vex_statement_for_observation(
                    bom_vex_statement, observation, previous_vex_statement, values_before
                )
                if vex_statement_found:
                    break

        if not vex_statement_found:
            for vex_statement in self.vex_statements:
                vex_statement_found = _apply_vex_statement_for_observation(
                    vex_statement, observation, previous_vex_statement, values_before
                )
                if vex_statement_found:
                    break

        if not vex_statement_found and observation.origin_component_purl:
            search_purl = _get_search_purl(observation.origin_component_purl)
            if search_purl:
                component_vex_statements = self._get_component_vex_statements(search_purl)
                for component_vex_statement in component_vex_statements:
                    vex_statement_found = _apply_vex_statement_for_observation(
                        component_vex_statement, observation, previous_vex_statement, values_before
                    )
                    if vex_statement_found:
                        break

        # Write observation and observation log if no vex_statement was found but there was one before
        if not vex_statement_found and (previous_vex_statement != observation.vex_statement or observation.vex_status):
            write_observation_log_no_vex_statement(observation, previous_vex_statement, values_before)

    def _get_bom_vex_statements(self, cyclonedx_bom_link: str) -> list[VEX_Statement]:
        if cyclonedx_bom_link not in self.bom_vex_statements:
            self.bom_vex_statements[cyclonedx_bom_link] = list(
                VEX_Statement.objects.filter(component_cyclonedx_bom_link=cyclonedx_bom_link).order_by("-pk")
            )
        return self.bom_vex_statements[cyclonedx_bom_link]

    def _get_component_vex_statements(self, search_purl: str) -> list[VEX_Statement]:
        if search_purl not in self.component_vex_statements:
            self.component_vex_statements[search_purl] = list(
                VEX_Statement.objects.filter(product_purl__startswith=search_purl, component_purl="").order_by("-pk")
            )
        return self.component_vex_statements[search_purl]


def _apply_vex_statement_for_observation(
    vex_statement: VEX_Statement,
    observation: Observation,
    previous_vex_statement: Optional[VEX_Statement],
    values_before: Optional[dict[str, Any]] = None,
) -> bool:
    if vex_statement.vulnerability_id == observation.vulnerability_id and (
        _match_purls(vex_statement, observation)
        or (vex_statement.component_cyclonedx_bom_link and _match_cyclonedx_bom_links(vex_statement, observation))
    ):
        if values_before is None:
            values_before = get_field_values(observation)
        previous_current_status = observation.current_status
        previous_vex_status = observation.vex_status
        observation.vex_status = _get_secobserve_status(vex_statement.status)
        observation.current_status = get_current_status(observation)

        previous_current_vex_justification = observation.current_vex_justification
        previous_vex_vex_justification = observation.vex_vex_justification
        observation.vex_vex_justification = vex_statement.justification
        observation.current_vex_justification = get_current_vex_justification(observation)

        observation.vex_statement = vex_statement

        if vex_statement.remediation:
            observation.recommendation = vex_statement.remediation

        # Write observation and observation and push to issue tracker log if something has been changed
        if (
            previous_current_status != observation.current_status
            or previous_vex_status != observation.vex_status
            or previous_vex_statement != observation.vex_statement
            or previous_vex_vex_justification != observation.vex_vex_justification
            or previous_current_vex_justification != observation.current_vex_justification
        ):
            _write_observation_log(
                observation,
                vex_statement,
                previous_current_status,
                previous_current_vex_justification,
                values_before,
            )
            push_observation_to_issue_tracker(observation, get_current_user())
        return True

    return False


def _match_purls(vex_statement: VEX_Statement, observation: Observation) -> bool:
    product_purl = (
        observation.branch.purl if observation.branch and observation.branch.purl else observation.product.purl
    )

    if vex_statement.product_cpe23:
        return _match_product_cpe23(vex_statement, observation)

    if not vex_statement.product_purl and not vex_statement.component_purl:
        return False

    if vex_statement.product_purl and vex_statement.component_purl:
        return _match_purl(vex_statement.product_purl, product_purl) and _match_purl(
            vex_statement.component_purl, observation.origin_component_purl
        )

    if vex_statement.product_purl and not vex_statement.component_purl:
        if _match_purl(vex_statement.product_purl, product_purl):
            return True
        return _match_purl(vex_statement.product_purl, observation.origin_component_purl)

    return False


def _match_product_cpe23(vex_statement: VEX_Statement, observation: Observation) -> bool:
    product_cpe23 = (
        observation.branch.cpe23 if observation.branch and observation.branch.cpe23 else observation.product.cpe23
    )
    if not _match_cpe23(vex_statement.product_cpe23, product_cpe23):
        return False
    if vex_statement.component_purl:
        return _match_purl(vex_statement.component_purl, observation.origin_component_purl)
    # Without a component, a statement for a variant (e.g. a cloud image of SUSE) says nothing about the platform
    return all(
        vex_attribute in ("*", product_attribute)
        for vex_attribute, product_attribute in zip(
            _split_cpe23(vex_statement.product_cpe23), _split_cpe23(product_cpe23)
        )
    )


def _match_purl(vex_purl_str: Optional[str], observation_purl_str: Optional[str]) -> bool:
    if not vex_purl_str and not observation_purl_str:
        return True

    if not vex_purl_str or not observation_purl_str:
        return False

    try:
        vex_purl = PackageURL.from_string(vex_purl_str)
        observation_purl = PackageURL.from_string(observation_purl_str)
    except ValueError:
        return False

    if (  # pylint: disable=too-many-boolean-expressions
        vex_purl.type != observation_purl.type
        or vex_purl.namespace != observation_purl.namespace
        or vex_purl.name != observation_purl.name
        or (vex_purl.version and observation_purl.version and vex_purl.version != observation_purl.version)
        or (vex_purl.subpath and observation_purl.subpath and vex_purl.subpath != observation_purl.subpath)
        or not _check_qualifiers(vex_purl.qualifiers, observation_purl.qualifiers)
    ):
        return False

    return True


def _match_cpe23(vex_cpe23: str, observation_cpe23: str) -> bool:
    if not vex_cpe23 or not observation_cpe23:
        return False

    return _get_search_cpe23(vex_cpe23) == _get_search_cpe23(observation_cpe23) and all(
        vex_attribute == observation_attribute or "*" in (vex_attribute, observation_attribute)
        for vex_attribute, observation_attribute in zip(_split_cpe23(vex_cpe23), _split_cpe23(observation_cpe23))
    )


def _match_cyclonedx_bom_links(vex_statement: VEX_Statement, observation: Observation) -> bool:
    if not vex_statement.component_cyclonedx_bom_link or not observation.origin_component_cyclonedx_bom_link:
        return False

    return vex_statement.component_cyclonedx_bom_link == observation.origin_component_cyclonedx_bom_link


def _check_qualifiers(vex_qualifiers: Optional[str | dict], observation_qualifiers: Optional[str | dict]) -> bool:
    if not vex_qualifiers and not observation_qualifiers:
        return True

    if not vex_qualifiers or not observation_qualifiers:
        return True

    if isinstance(vex_qualifiers, str) and isinstance(observation_qualifiers, str):
        return vex_qualifiers == observation_qualifiers

    if isinstance(vex_qualifiers, dict) and isinstance(observation_qualifiers, dict):
        for key, value in vex_qualifiers.items():
            if observation_qualifiers.get(key) is not None and observation_qualifiers.get(key) != value:
                return False
        for key, value in observation_qualifiers.items():
            if vex_qualifiers.get(key) is not None and vex_qualifiers.get(key) != value:
                return False
        return True

    return False


def _get_secobserve_status(vex_status: str) -> str:
    if vex_status == VEX_Status.VEX_STATUS_NOT_AFFECTED:
        return Status.STATUS_NOT_AFFECTED
    if vex_status == VEX_Status.VEX_STATUS_FIXED:
        return Status.STATUS_RESOLVED
    if vex_status == VEX_Status.VEX_STATUS_UNDER_INVESTIGATION:
        return Status.STATUS_IN_REVIEW
    if vex_status == VEX_Status.VEX_STATUS_FALSE_POSITIVE:
        return Status.STATUS_FALSE_POSITIVE
    if vex_status == VEX_Status.VEX_STATUS_AFFECTED:
        return Status.STATUS_AFFECTED
    return Status.STATUS_OPEN


def _write_observation_log(
    observation: Observation,
    vex_statement: VEX_Statement,
    previous_status: str,
    previous_vex_justification: str,
    values_before: dict[str, Any],
) -> None:
    if previous_status != observation.current_status:
        status = observation.current_status
    else:
        status = ""

    if previous_vex_justification != observation.current_vex_justification:
        vex_justification = observation.current_vex_justification
    else:
        vex_justification = ""

    comment = f"{Observation_Log_Comment.COMMENT_PREFIX_UPDATED_BY_VEX_STATEMENT}{vex_statement.document.document_id}"

    if vex_statement.impact:
        comment = f"{comment}\n\n{vex_statement.impact}"

    risk_acceptance_expiry_date = (
        calculate_risk_acceptance_expiry_date(observation.product) if status == Status.STATUS_RISK_ACCEPTED else None
    )

    create_observation_log(
        observation=observation,
        severity="",
        status=status,
        priority=None,
        priority_changed=False,
        comment=comment,
        vex_justification=vex_justification,
        vex_remediations=None,
        assessment_status=Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED,
        risk_acceptance_expiry_date=risk_acceptance_expiry_date,
        values_before=values_before,
    )


def write_observation_log_no_vex_statement(
    observation: Observation,
    previous_vex_statement: Optional[VEX_Statement],
    values_before: Optional[dict[str, Any]] = None,
) -> None:
    if values_before is None:
        values_before = get_field_values(observation)

    observation.vex_status = ""
    previous_status = observation.current_status
    observation.current_status = get_current_status(observation)
    log_status = observation.current_status if previous_status != observation.current_status else ""

    observation.vex_vex_justification = ""
    previous_vex_justification = observation.current_vex_justification
    observation.current_vex_justification = get_current_vex_justification(observation)
    log_vex_justification = (
        observation.current_vex_justification
        if previous_vex_justification != observation.current_vex_justification
        else ""
    )

    observation.vex_vex_remediations = None
    previous_vex_remediations = observation.current_vex_remediations
    observation.current_vex_remediations = get_current_vex_remediations(observation)
    log_vex_remediations = (
        observation.current_vex_remediations
        if previous_vex_remediations != observation.current_vex_remediations
        else None
    )

    if previous_vex_statement:
        log_comment = (
            Observation_Log_Comment.COMMENT_PREFIX_REMOVED_VEX_STATEMENT + previous_vex_statement.document.document_id
        )
    else:
        log_comment = Observation_Log_Comment.COMMENT_REMOVED_UNKNOWN_VEX_STATEMENT

    risk_acceptance_expiry_date = (
        calculate_risk_acceptance_expiry_date(observation.product)
        if log_status == Status.STATUS_RISK_ACCEPTED
        else None
    )

    create_observation_log(
        observation=observation,
        severity="",
        status=log_status,
        priority=None,
        priority_changed=False,
        comment=log_comment,
        vex_justification=log_vex_justification,
        vex_remediations=log_vex_remediations,
        assessment_status=Assessment_Status.ASSESSMENT_STATUS_AUTO_APPROVED,
        risk_acceptance_expiry_date=risk_acceptance_expiry_date,
        values_before=values_before,
    )


def apply_vex_statements_after_import(product_purls: set[str], vex_statements: set[VEX_Statement]) -> None:
    # A set has no order, but the newest statement shall win if several match an observation
    sorted_vex_statements = sorted(vex_statements, key=lambda vex_statement: vex_statement.pk)

    # Alternative 1, apply VEX statements with PURLs or CPEs
    # Step 1.1, apply VEX statement to products
    _apply_vex_to_product(product_purls, sorted_vex_statements)

    # Step 1.2, apply VEX statement without component_purl to components
    _apply_vex_without_component_purl(sorted_vex_statements)

    # Alternative 2, apply VEX statements with BOM-Links
    _apply_vex_with_bom_link(sorted_vex_statements)


def _apply_vex_to_product(product_purls: set[str], vex_statements: list[VEX_Statement]) -> None:
    search_filters = [
        {"purl__startswith": search_purl}
        for product_purl in product_purls
        if (search_purl := _get_search_purl(product_purl))
    ]
    search_cpes = {
        _get_search_cpe23(vex_statement.product_cpe23)
        for vex_statement in vex_statements
        if vex_statement.product_cpe23
    }
    search_filters += [{"cpe23__startswith": search_cpe} for search_cpe in search_cpes]

    products: set[Product] = set()
    for search_filter in search_filters:
        products.update(Product.objects.filter(**search_filter))
        branches = Branch.objects.filter(**search_filter)
        for branch in branches:
            products.add(branch.product)

    vulnerability_ids = {vex_statement.vulnerability_id for vex_statement in vex_statements}
    for product in products:
        observations = Observation.objects.filter(product=product, vulnerability_id__in=vulnerability_ids)
        for observation in observations:
            for vex_statement in reversed(vex_statements):
                # Vendors publish the same statement for several variants of a platform, one of them is enough
                if _apply_vex_statement_for_observation(vex_statement, observation, observation.vex_statement):
                    break


def _apply_vex_without_component_purl(vex_statements: list[VEX_Statement]) -> None:
    for vex_statement in vex_statements:
        if vex_statement.product_purl and not vex_statement.component_purl:
            search_purl = _get_search_purl(vex_statement.product_purl)
            if not search_purl:
                continue

            observations = Observation.objects.filter(origin_component_purl__startswith=search_purl)
            for observation in observations:
                _apply_vex_statement_for_observation(vex_statement, observation, observation.vex_statement)


def _apply_vex_with_bom_link(vex_statements: list[VEX_Statement]) -> None:
    bom_links: dict[str, list[VEX_Statement]] = {}
    for vex_statement in vex_statements:
        if vex_statement.component_cyclonedx_bom_link:
            if bom_links.get(vex_statement.component_cyclonedx_bom_link):
                bom_links.get(vex_statement.component_cyclonedx_bom_link, []).append(vex_statement)
            else:
                bom_links[vex_statement.component_cyclonedx_bom_link] = [vex_statement]

    observations = Observation.objects.filter(origin_component_cyclonedx_bom_link__in=bom_links)
    for observation in observations:
        for vex_statement in bom_links.get(observation.origin_component_cyclonedx_bom_link, []):
            _apply_vex_statement_for_observation(vex_statement, observation, observation.vex_statement)


def _get_search_purl(purl_string: str) -> Optional[str]:
    try:
        purl = PackageURL.from_string(purl_string)
    except ValueError:
        return None

    search_purl = PackageURL(type=purl.type, namespace=purl.namespace, name=purl.name).to_string()
    return search_purl


def _get_search_cpe23(cpe23: str) -> str:
    # cpe:2.3:<part>:<vendor>:<product>:
    return ":".join(_split_cpe23(cpe23)[:5]) + ":"


def _split_cpe23(cpe23: str) -> list[str]:
    # Colons within an attribute are escaped with a backslash
    return re.split(r"(?<!\\):", cpe23)
