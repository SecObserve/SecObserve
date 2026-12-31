import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from itertools import batched
from json import dumps, loads
from typing import Any, Callable, Optional

import environ
import requests
from packageurl import PackageURL
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from application.core.models import Branch, Observation, Product
from application.core.types import OSVLinuxDistribution
from application.import_observations.models import OSV_Cache
from application.import_observations.parsers.base_parser import BaseParser
from application.import_observations.parsers.osv.rpm import RpmVersion
from application.import_observations.parsers.osv.versions import (
    parse_apk_version,
    parse_deb_version,
)
from application.import_observations.types import ExtendedSemVer, Parser_Type
from application.licenses.models import License_Component

logger = logging.getLogger("secobserve.import_observations")

env = environ.Env()

OSV_VULNERABILITY_URL = "https://api.osv.dev/v1/vulns/"
OSV_REQUEST_TIMEOUT = 60
OSV_MAX_RETRIES = 5
OSV_BACKOFF_FACTOR = 1.0
OSV_CACHE_BATCH_SIZE = 1000

# Returns a comparable version or None, if the version is not valid
VersionParser = Callable[[Optional[str]], Any]


@dataclass(frozen=True)
class OSV_Vulnerability:
    id: str
    modified: datetime


@dataclass
class OSV_Component:
    license_component: License_Component
    vulnerabilities: set[OSV_Vulnerability]


@dataclass
class Event:
    type: str
    introduced: str = ""
    fixed: str = ""
    last_affected: str = ""


OSV_Non_Linux_Ecosystems = {
    "bitnami": "Bitnami",
    "conan": "ConanCenter",
    "cran": "CRAN",
    "cargo": "crates.io",
    "composer": "Packagist",
    "golang": "Go",
    "hackage": "Hackage",
    "hex": "Hex",
    "maven": "Maven",
    "npm": "npm",
    "nuget": "NuGet",
    "pub": "Pub",
    "pypi": "PyPI",
    "gem": "RubyGems",
    "swift": "SwiftURL",
}

OSV_Linux_Purl_Types = frozenset({"apk", "deb", "rpm"})

# Packages of Docker Hardened Images are recognized by the namespace of their purl, independent of the
# Linux distribution of the product or branch, which applies to the other packages of the image.
OSV_DOCKER_HARDENED_IMAGES = "Docker Hardened Images"
OSV_DOCKER_HARDENED_IMAGES_PURL_NAMESPACE = "dhi"
OSV_Docker_Hardened_Images_Distributions = {"apk": "Alpine", "deb": "Debian"}
OSV_Docker_Hardened_Images_Releases = {"apk": r"dhi-(\d+\.\d+)", "deb": r"dhi-(\d+)"}

# The OSV API finds nothing for the purls of these packages if they have a distro qualifier
OSV_Autodetected_Query_Packages = frozenset({("apk", "alpine"), ("deb", "debian")})

# OSV lists the packages of these distributions by the name of their source package, e.g. "openssl" for "libssl3".
# All others are left out deliberately, e.g. Wolfi and TuxCare, whose advisories name the binary packages as well.
# Docker Hardened Images do that too, but not for all binary packages, so both names are used, see get_packages().
OSV_Source_Package_Distributions = {
    "apk": frozenset({OSVLinuxDistribution.DISTRIBUTION_ALPINE, OSV_DOCKER_HARDENED_IMAGES}),
    "deb": frozenset(
        {
            OSVLinuxDistribution.DISTRIBUTION_DEBIAN,
            OSVLinuxDistribution.DISTRIBUTION_UBUNTU,
            OSV_DOCKER_HARDENED_IMAGES,
        }
    ),
}

# The release of these distributions can be set partially, e.g. "enterprise_linux:9" for all of
# "enterprise_linux:9::*". This works when filtering the affected ecosystems, but the OSV API finds
# nothing for it. So they are queried by the distribution, the parser then filters by the release.
OSV_Distributions_Queried_Without_Release = frozenset(
    {
        OSVLinuxDistribution.DISTRIBUTION_OPENSUSE,
        OSVLinuxDistribution.DISTRIBUTION_REDHAT,
        OSVLinuxDistribution.DISTRIBUTION_SUSE,
    }
)


class OSVParser(BaseParser):
    @classmethod
    def get_name(cls) -> str:
        return "OSV (Open Source Vulnerabilities)"

    @classmethod
    def get_type(cls) -> str:
        return Parser_Type.TYPE_SCA

    def get_observations(  # pylint: disable=too-many-locals
        self, data: list[OSV_Component], product: Product, branch: Optional[Branch]
    ) -> tuple[list[Observation], str]:
        observations = []

        # The same advisory is reported for many components, so it is looked up, downloaded and
        # deserialized once per scan instead of once per component.
        osv_cache = self._fill_osv_cache(_unique_vulnerabilities(data))
        parsed_vulnerabilities: dict[str, tuple[dict, str]] = {}

        for osv_component in data:
            for vulnerability in sorted(osv_component.vulnerabilities, key=lambda x: x.id):
                parsed_vulnerability = parsed_vulnerabilities.get(vulnerability.id)
                if parsed_vulnerability is None:
                    osv_cache_item = osv_cache.get(vulnerability.id)
                    if not osv_cache_item:
                        logger.warning("OSV vulnerability %s not found", vulnerability.id)
                        continue
                    osv_vulnerability = loads(osv_cache_item.data)
                    parsed_vulnerability = (osv_vulnerability, dumps(osv_vulnerability))
                    parsed_vulnerabilities[vulnerability.id] = parsed_vulnerability

                osv_vulnerability, osv_vulnerability_evidence = parsed_vulnerability
                if osv_vulnerability.get("withdrawn"):
                    continue

                vulnerability_id, vulnerability_id_aliases = self._get_osv_ids(osv_vulnerability)
                osv_cvss3_vector, osv_cvss4_vector = self._get_cvss(osv_vulnerability)

                try:
                    parsed_purl = PackageURL.from_string(osv_component.license_component.component_purl)
                except ValueError as e:
                    logger.error("Invalid PURL %s: %s", osv_component.license_component.component_purl, str(e))
                    continue

                affected_ecosystems = self._get_affected_ecosystems(parsed_purl, osv_vulnerability, product, branch)

                component_in_versions = None
                component_in_ranges = None
                recommendation = ""
                events = []

                for affected_ecosystem in affected_ecosystems:
                    source_name, source_version = _get_affected_source_package(parsed_purl, affected_ecosystem)
                    component_version = source_version or osv_component.license_component.component_version
                    component_in_versions = self._is_version_in_affected(component_version, affected_ecosystem)
                    component_in_ranges, fixed_version, affected_events = self._is_version_in_ranges(
                        parsed_purl,
                        component_version,
                        affected_ecosystem,
                    )

                    events.extend(affected_events)

                    if component_in_versions or component_in_ranges:
                        affected_cvss3_vector, affected_cvss4_vector = self._get_affected_cvss(affected_ecosystem)
                        if affected_cvss3_vector:
                            osv_cvss3_vector = affected_cvss3_vector
                        if affected_cvss4_vector:
                            osv_cvss4_vector = affected_cvss4_vector

                        if fixed_version:
                            recommendation = self._get_recommendation(fixed_version, source_name, source_version)

                        break

                if affected_ecosystems and (
                    (component_in_versions is None and component_in_ranges is None)
                    or component_in_versions is True
                    or component_in_ranges is not False
                ):
                    observation = Observation(
                        title=vulnerability_id,
                        description=self._get_description(
                            osv_vulnerability,
                            component_in_versions,
                            component_in_ranges,
                            events,
                        ),
                        recommendation=recommendation,
                        cvss3_vector=osv_cvss3_vector,
                        cvss4_vector=osv_cvss4_vector,
                        vulnerability_id=vulnerability_id,
                        vulnerability_id_aliases=vulnerability_id_aliases,
                        origin_component_name=osv_component.license_component.component_name,
                        origin_component_version=osv_component.license_component.component_version,
                        origin_component_type=osv_component.license_component.component_type,
                        origin_component_purl=osv_component.license_component.component_purl,
                        origin_component_cpe=osv_component.license_component.component_cpe,
                        origin_component_cyclonedx_bom_link=osv_component.license_component.component_cyclonedx_bom_link,  # noqa: E501 pylint: disable=line-too-long
                        origin_component_dependencies=osv_component.license_component.component_dependencies,
                        origin_component_url=osv_component.license_component.component_url,
                    )
                    observations.append(observation)

                    observation.unsaved_references = self._get_references(osv_vulnerability)

                    evidence = []
                    evidence.append("OSV Vulnerability")
                    evidence.append(osv_vulnerability_evidence)
                    observation.unsaved_evidences.append(evidence)

        return observations, self.get_name()

    def _fill_osv_cache(self, ordered_vulnerabilities: list[OSV_Vulnerability]) -> dict[str, OSV_Cache]:
        vulnerability_ids_tmp = {vulnerability.id: vulnerability.modified for vulnerability in ordered_vulnerabilities}
        vulnerabilities_from_cache = []
        # Batched to stay below the parameter limits of the databases
        for osv_ids in batched(vulnerability_ids_tmp, OSV_CACHE_BATCH_SIZE):
            vulnerabilities_from_cache += list(OSV_Cache.objects.filter(osv_id__in=osv_ids))
        # Sets, because they are looked up once per vulnerability of the whole scan
        valid_vulnerability_ids = {
            vulnerability.osv_id
            for vulnerability in vulnerabilities_from_cache
            if vulnerability.modified >= vulnerability_ids_tmp[vulnerability.osv_id]
        }
        invalid_vulnerability_ids = {
            vulnerability.osv_id
            for vulnerability in vulnerabilities_from_cache
            if vulnerability.modified < vulnerability_ids_tmp[vulnerability.osv_id]
        }
        for osv_ids in batched(invalid_vulnerability_ids, OSV_CACHE_BATCH_SIZE):
            OSV_Cache.objects.filter(osv_id__in=osv_ids).delete()
        missing_osv_vulnerabilities = []
        for osv_vulnerability in ordered_vulnerabilities:
            if osv_vulnerability.id not in valid_vulnerability_ids:
                missing_osv_vulnerabilities.append(osv_vulnerability)

        session = create_osv_session()

        def _read_osv_vulnerability(osv_vulnerability: OSV_Vulnerability) -> OSV_Cache:
            with _OSV_REQUEST_SLOTS:
                response = session.get(
                    url=f"{OSV_VULNERABILITY_URL}{osv_vulnerability.id}",
                    timeout=OSV_REQUEST_TIMEOUT,
                )
            response.raise_for_status()
            return OSV_Cache(osv_id=osv_vulnerability.id, modified=osv_vulnerability.modified, data=response.text)

        with session, ThreadPoolExecutor(max_workers=_get_osv_max_threads()) as executor:
            osv_cache_items_from_osv = list(executor.map(_read_osv_vulnerability, missing_osv_vulnerabilities))

        if osv_cache_items_from_osv:
            # Several products are scanned at the same time, another scan may have stored the same advisory
            OSV_Cache.objects.bulk_create(
                osv_cache_items_from_osv, batch_size=OSV_CACHE_BATCH_SIZE, ignore_conflicts=True
            )

        valid_osv_cache_items = [
            vulnerability
            for vulnerability in vulnerabilities_from_cache
            if vulnerability.osv_id not in invalid_vulnerability_ids
        ]

        relevant_osv_cache_items = valid_osv_cache_items + osv_cache_items_from_osv
        osv_cache = {osv_cache_item.osv_id: osv_cache_item for osv_cache_item in relevant_osv_cache_items}
        return osv_cache

    def _get_osv_ids(self, osv_vulnerability: dict) -> tuple[str, str]:
        osv_id = str(osv_vulnerability.get("id", ""))

        aliases: list[str] = []
        cve_to_swap = None
        cve_found = False
        for alias in osv_vulnerability.get("aliases", []):
            aliases.append(str(alias))
            if not osv_id.startswith("CVE-") and str(alias).startswith("CVE-"):
                if cve_found:
                    cve_to_swap = None
                else:
                    cve_to_swap = str(alias)
                    cve_found = True
        for alias in osv_vulnerability.get("upstream", []):
            aliases.append(str(alias))
            if not osv_id.startswith("CVE-") and str(alias).startswith("CVE-"):
                if cve_found:
                    cve_to_swap = None
                else:
                    cve_to_swap = str(alias)
                    cve_found = True

        if cve_to_swap:
            aliases.insert(0, osv_id)
            osv_id = cve_to_swap
            aliases = [x for x in aliases if x != cve_to_swap]

        aliases.sort()
        return osv_id, ", ".join(aliases)

    def _get_description(
        self,
        osv_vulnerability: dict,
        component_in_versions: Optional[bool],
        component_in_ranges: Optional[bool],
        events: list[Event],
    ) -> str:
        osv_description_parts: list[str] = []
        summary = str(osv_vulnerability.get("summary") or "")
        details = str(osv_vulnerability.get("details") or "")
        # The summary is often only the beginning of the details, sometimes cut off with an ellipsis
        if summary and not details.startswith(summary.removesuffix("…")):
            osv_description_parts.append(summary)
        if details:
            osv_description_parts.append(details)

        if component_in_versions:
            osv_description_parts.append("**Confidence: High** (Component found in affected versions)")
        elif component_in_ranges:
            osv_description_parts.append("**Confidence: High** (Component found in affected ranges)")
        elif component_in_versions is None and component_in_ranges is None:
            osv_description_parts.append("**Confidence: Low** (No information about affected versions or ranges)")
        elif component_in_ranges is None:
            osv_description_parts.append("**Confidence: Low** (Events could not be evaluated)")
            osv_description_parts.append("**Events:**")
            for event in events:
                if event.fixed:
                    upper_bound = f"Fixed: {event.fixed}"
                elif event.last_affected:
                    upper_bound = f"Last affected: {event.last_affected}"
                else:
                    upper_bound = "Not fixed"
                osv_description_parts.append(f"* {event.type}: Introduced: {event.introduced} - {upper_bound}")

        return "\n\n".join(osv_description_parts)

    def _get_cvss(self, osv_vulnerability: dict) -> tuple[str, str]:
        return self._get_cvss_from_severities(osv_vulnerability.get("severity", []))

    def _get_cvss_from_severities(self, severities: list[dict]) -> tuple[str, str]:
        cvss3_vector = ""
        cvss4_vector = ""

        for severity in severities:
            labelled_version = {"CVSS_V3": 3, "CVSS_V4": 4}.get(severity.get("type", ""))
            vector = severity.get("score") or ""
            if not labelled_version or not vector:
                continue

            # Advisories sometimes label a vector with the wrong CVSS version, then the prefix of the vector is decisive
            version = labelled_version
            if vector.startswith("CVSS:3"):
                version = 3
            elif vector.startswith("CVSS:4"):
                version = 4

            # A mislabelled vector must not overwrite a correctly labelled one
            if version == 3 and (version == labelled_version or not cvss3_vector):
                cvss3_vector = vector
            if version == 4 and (version == labelled_version or not cvss4_vector):
                cvss4_vector = vector

        return cvss3_vector, cvss4_vector

    def _get_references(self, osv_vulnerability: dict) -> list[str]:
        references = []
        for reference in osv_vulnerability.get("references", []):
            references.append(reference.get("url"))
        return references

    def _get_affected_ecosystems(
        self,
        parsed_purl: PackageURL,
        osv_vulnerability: dict,
        product: Product,
        branch: Optional[Branch],
    ) -> list[dict]:

        affected_by_name: dict[str, list[dict]] = {}

        package_osv_ecosystem = self.get_osv_ecosystem(parsed_purl, product, branch)

        for affected_item in osv_vulnerability.get("affected", []):
            package = affected_item.get("package", {})
            affected_ecosystem = package.get("ecosystem")
            affected_name = package.get("name")

            if affected_ecosystem and package_osv_ecosystem and affected_ecosystem.startswith(package_osv_ecosystem):
                affected_by_name.setdefault(affected_name, []).append(affected_item)

        for package_name, _ in self.get_packages(parsed_purl, package_osv_ecosystem):
            if package_name in affected_by_name:
                return affected_by_name[package_name]

        return []

    def get_query_osv_ecosystem(
        self, parsed_purl: PackageURL, product: Product, branch: Optional[Branch]
    ) -> Optional[str]:
        """The ecosystem to query OSV for a Linux package by name and version. None means that
        the package is queried by its purl."""
        if parsed_purl.type not in OSV_Linux_Purl_Types:
            return None

        dhi_osv_ecosystem = _get_dhi_osv_ecosystem(parsed_purl)
        if dhi_osv_ecosystem:
            # The OSV API ignores the release in the purl, but finds nothing for the ecosystem without a release
            return dhi_osv_ecosystem if dhi_osv_ecosystem.count(":") == 2 else None

        configured_osv_ecosystem = self._get_configured_osv_ecosystem(product, branch)
        if configured_osv_ecosystem:
            distribution = configured_osv_ecosystem.split(":", 1)[0]
            if distribution in OSV_Distributions_Queried_Without_Release:
                return distribution
            return configured_osv_ecosystem

        package_osv_ecosystem = self._get_linux_package_osv_ecosystem(parsed_purl, None)
        source_name, _ = _get_source_package(parsed_purl, package_osv_ecosystem)
        # The OSV API ignores the source package in a purl, so a package that has one is queried by name as well
        if source_name or (parsed_purl.type, parsed_purl.namespace) in OSV_Autodetected_Query_Packages:
            return package_osv_ecosystem

        return None

    def get_osv_ecosystem(self, parsed_purl: PackageURL, product: Product, branch: Optional[Branch]) -> Optional[str]:
        """The OSV ecosystem of a package, used by the scan and the delta scan. For a Linux package it can be
        a prefix of the affected ecosystems, e.g. "Red Hat:enterprise_linux:9". None means that it is unknown."""
        if parsed_purl.type not in OSV_Linux_Purl_Types:
            return OSV_Non_Linux_Ecosystems.get(parsed_purl.type)

        return _get_dhi_osv_ecosystem(parsed_purl) or self._get_linux_package_osv_ecosystem(
            parsed_purl, self._get_configured_osv_ecosystem(product, branch)
        )

    def get_query_version(self, parsed_purl: PackageURL, osv_ecosystem: Optional[str]) -> Optional[str]:
        _, source_version = _get_source_package(parsed_purl, osv_ecosystem)
        version = source_version or parsed_purl.version
        if version and parsed_purl.type == "rpm":
            # OSV compares a missing epoch as 0
            version, _ = self._get_version_and_parser(parsed_purl, version)
        return version

    def get_packages(self, parsed_purl: PackageURL, osv_ecosystem: Optional[str]) -> list[tuple[str, Optional[str]]]:
        """The names a package can have in OSV with their versions, the most specific one first. Advisories of Docker
        Hardened Images name the source package, the binary package or both, with different affected versions."""
        package_name = self.get_package_name(parsed_purl, osv_ecosystem)
        packages = [(package_name, self.get_query_version(parsed_purl, osv_ecosystem))]
        if _get_dhi_osv_ecosystem(parsed_purl) and package_name != parsed_purl.name:
            packages.insert(0, (parsed_purl.name, parsed_purl.version))
        return packages

    def _get_recommendation(self, fixed_version: str, source_name: str, source_version: str) -> str:
        """The fixed version is a version of the source package. That is only mentioned if the source package
        has its own version, otherwise the fixed version fits the component as well."""
        if source_version:
            return f"Update to version {fixed_version} of the source package {source_name}"
        return f"Update to version {fixed_version}"

    def _get_configured_osv_ecosystem(self, product: Product, branch: Optional[Branch]) -> Optional[str]:
        if branch and branch.osv_linux_distribution and branch.osv_linux_release:
            return f"{branch.osv_linux_distribution}:{branch.osv_linux_release}"
        if branch and branch.osv_linux_distribution:
            return branch.osv_linux_distribution

        if product.osv_linux_distribution and product.osv_linux_release:
            return f"{product.osv_linux_distribution}:{product.osv_linux_release}"
        if product.osv_linux_distribution:
            return product.osv_linux_distribution

        return None

    def _get_linux_package_osv_ecosystem(
        self, parsed_purl: PackageURL, package_osv_ecosystem: Optional[str]
    ) -> Optional[str]:
        if not package_osv_ecosystem:
            package_osv_ecosystem = self._get_linux_package_osv_ecosystem_apk(parsed_purl)
        if not package_osv_ecosystem:
            package_osv_ecosystem = self._get_linux_package_osv_ecosystem_deb(parsed_purl)
        return package_osv_ecosystem

    def _get_linux_package_osv_ecosystem_apk(self, parsed_purl: PackageURL) -> Optional[str]:
        package_osv_ecosystem = None

        if parsed_purl.qualifiers and isinstance(parsed_purl.qualifiers, dict):
            package_type = parsed_purl.type
            if package_type == "apk" and parsed_purl.namespace == "alpine":
                distro = parsed_purl.qualifiers.get("distro")
                if distro:
                    if distro.startswith("alpine-"):
                        distro = distro[7:]
                    distro_parts = distro.split(".")
                    if len(distro_parts) >= 2 and distro_parts[0].isdigit() and distro_parts[1].isdigit():
                        distro_version = f"{distro_parts[0]}.{distro_parts[1]}"
                        package_osv_ecosystem = f"{OSVLinuxDistribution.DISTRIBUTION_ALPINE}:v{distro_version}"
            elif package_type == "apk" and parsed_purl.namespace == "chainguard":
                package_osv_ecosystem = OSVLinuxDistribution.DISTRIBUTION_CHAINGUARD
            elif package_type == "apk" and parsed_purl.namespace == "wolfi":
                package_osv_ecosystem = OSVLinuxDistribution.DISTRIBUTION_WOLFI

        return package_osv_ecosystem

    def _get_linux_package_osv_ecosystem_deb(self, parsed_purl: PackageURL) -> Optional[str]:
        package_osv_ecosystem = None

        if parsed_purl.qualifiers and isinstance(parsed_purl.qualifiers, dict):
            package_type = parsed_purl.type
            if package_type == "deb" and parsed_purl.namespace == "debian":
                distro = parsed_purl.qualifiers.get("distro")
                if distro:
                    if distro.startswith("debian-"):
                        distro = distro[7:]
                    distro_parts = distro.split(".")
                    if len(distro_parts) >= 1 and distro_parts[0].isdigit():
                        package_osv_ecosystem = f"{OSVLinuxDistribution.DISTRIBUTION_DEBIAN}:{distro_parts[0]}"
            elif package_type == "deb" and parsed_purl.namespace == "ubuntu":
                distro = parsed_purl.qualifiers.get("distro")
                if distro:
                    if distro.startswith("ubuntu-"):
                        distro = distro[7:]
                    distro_parts = distro.split(".")
                    if len(distro_parts) >= 2:
                        if distro_parts[0].isdigit() and int(distro_parts[0]) % 2 == 0 and distro_parts[1] == "04":
                            package_osv_ecosystem = (
                                f"{OSVLinuxDistribution.DISTRIBUTION_UBUNTU}:{distro_parts[0]}.{distro_parts[1]}:LTS"
                            )
                        else:
                            package_osv_ecosystem = (
                                f"{OSVLinuxDistribution.DISTRIBUTION_UBUNTU}:{distro_parts[0]}.{distro_parts[1]}"
                            )

        return package_osv_ecosystem

    def get_package_name(self, parsed_purl: PackageURL, osv_ecosystem: Optional[str]) -> str:
        source_name, _ = _get_source_package(parsed_purl, osv_ecosystem)
        if source_name:
            return source_name

        package_name = parsed_purl.name
        package_namespace = parsed_purl.namespace
        package_type = parsed_purl.type
        if package_namespace and OSV_Non_Linux_Ecosystems.get(package_type):
            if package_type == "maven":
                package_name = f"{package_namespace}:{package_name}"
            else:
                package_name = f"{package_namespace}/{package_name}"
        return package_name

    def _get_affected_cvss(self, affected: dict) -> tuple[str, str]:
        # The OSV schema defines a list of severities, but a single severity is accepted as well
        severities = affected.get("severity") or []
        if isinstance(severities, dict):
            severities = [severities]

        return self._get_cvss_from_severities(severities)

    def _is_version_in_affected(self, version: str, affected: dict) -> bool:
        if not version:
            return True

        versions = affected.get("versions", [])
        return version in versions

    def _is_version_in_ranges(  # pylint: disable=too-many-branches
        self, parsed_purl: PackageURL, version: str, affected: dict
    ) -> tuple[Optional[bool], Optional[str], list[Event]]:
        if not version:
            return None, None, []

        version, version_parser = self._get_version_and_parser(parsed_purl, version)

        events = self._get_events(affected)
        if not events and affected.get("versions"):
            # Without ranges, the list of affected versions is complete, e.g. for Docker Hardened Images.
            # The version has not been found in it, which is decisive even if the version cannot be parsed.
            return False, None, events

        version_semver = version_parser(version)
        if not version_semver:
            return None, None, events

        num_rejected_events = 0
        for event in events:
            if event.type in ("ECOSYSTEM", "SEMVER"):
                introduced_semver = version_parser(event.introduced)
                if not introduced_semver:
                    if not event.fixed and not event.last_affected:
                        # Without an upper bound, the fallback to 0.0.0 would mark every version as affected
                        continue
                    introduced_semver = version_parser("0.0.0")
                # OSV defines "0" as before all versions, but e.g. "0~2020" sorts before it for Debian and RPM
                is_introduced = event.introduced == "0" or introduced_semver <= version_semver

                if event.fixed:
                    fixed_semver = version_parser(event.fixed)
                    if not fixed_semver:
                        continue
                    if is_introduced and version_semver < fixed_semver:
                        return True, event.fixed, events
                elif event.last_affected:
                    # The range is closed by last_affected, the version of last_affected is still affected
                    last_affected_semver = version_parser(event.last_affected)
                    if not last_affected_semver:
                        continue
                    if is_introduced and version_semver <= last_affected_semver:
                        return True, None, events
                elif is_introduced:
                    # The range has no upper bound, all versions from introduced on are affected
                    return True, None, events

                num_rejected_events += 1

        # All events rejected means not affected, otherwise some events could not be evaluated
        return (False if num_rejected_events == len(events) else None), None, events

    def _get_version_and_parser(self, parsed_purl: PackageURL, version: str) -> tuple[str, VersionParser]:
        """The version, with its epoch if that is only known from the purl, and the parser for its type of package."""
        if parsed_purl.type == "apk":
            return version, parse_apk_version
        if parsed_purl.type not in ("deb", "rpm"):
            return version, ExtendedSemVer.parse

        version_parser: VersionParser = parse_deb_version if parsed_purl.type == "deb" else RpmVersion.parse
        if ":" in version:
            return version, version_parser

        qualifiers = parsed_purl.qualifiers if isinstance(parsed_purl.qualifiers, dict) else {}
        epoch = qualifiers.get("epoch")
        # If the source package has its own version, the epoch belongs only to the version of the binary package
        if epoch and epoch.isdigit() and "@" not in qualifiers.get("upstream", ""):
            return f"{epoch}:{version}", version_parser

        return version, _ignore_epoch(version_parser)

    def _get_events(self, affected: dict) -> list[Event]:
        events = []

        osv_ranges = affected.get("ranges", [])
        for osv_range in osv_ranges:
            event = Event(osv_range.get("type", ""))
            for osv_event in osv_range.get("events", []):
                introduced = osv_event.get("introduced", "")
                if introduced:
                    event.introduced = introduced
                fixed = osv_event.get("fixed", "")
                if fixed:
                    event.fixed = fixed
                last_affected = osv_event.get("last_affected", "")
                if last_affected:
                    event.last_affected = last_affected
                if event.introduced and (event.fixed or event.last_affected):
                    events.append(event)
                    event = Event(osv_range.get("type", ""))
            # A range that ends with introduced has no upper bound, e.g. an unmaintained crate or a malicious package
            # with all versions affected. Only the types are kept that _is_version_in_ranges can evaluate.
            if event.introduced and event.type in ("ECOSYSTEM", "SEMVER"):
                events.append(event)
        return events


def _get_osv_max_threads() -> int:
    return env.int("OSV_MAX_THREADS", default=32)


# Shared by all scans of the process, the background tasks scan several products at the same time
_OSV_REQUEST_SLOTS = threading.BoundedSemaphore(_get_osv_max_threads())


def create_osv_session(read_retries: Optional[int] = None) -> requests.Session:
    # urllib3 decrements `total` on every retried error, so connection/SSL failures (the
    # SSL EOF seen under load) are retried too, even though they are neither "connect" nor
    # "read" errors in its taxonomy.
    # Callers with a long timeout should limit `read_retries`, because every retried read
    # timeout waits for the full timeout again. `None` leaves the read retries to `total`.
    retry = Retry(
        total=OSV_MAX_RETRIES,
        read=read_retries,
        backoff_factor=OSV_BACKOFF_FACTOR,
        status_forcelist=(429, 500, 502, 503, 504),
        # /v1/querybatch is a POST, but it only reads, so retrying it is as safe as retrying the GETs.
        allowed_methods=frozenset({"GET", "POST"}),
        # Let urllib3 retry the status_forcelist codes silently; the caller's
        # raise_for_status() surfaces a clear HTTPError once the retries are exhausted.
        raise_on_status=False,
    )
    # Only one host (api.osv.dev) is contacted, so a single connection pool is enough; size it
    # to the worker count so concurrent threads reuse pooled connections instead of opening new ones.
    adapter = HTTPAdapter(max_retries=retry, pool_connections=1, pool_maxsize=_get_osv_max_threads())
    session = requests.Session()
    session.mount("https://", adapter)
    return session


def _ignore_epoch(version_parser: VersionParser) -> VersionParser:
    """Only used when neither the component version nor the purl has an epoch. The epoch is then
    unknown rather than 0, so the epoch of the fixed versions is ignored as well. This deliberately
    departs from RPM and Debian, where a missing epoch counts as 0, because SBOMs often leave the epoch out.
    An explicit epoch, including 0, is still compared strictly."""
    return lambda version: version_parser(version.split(":", 1)[-1] if version else version)


def _unique_vulnerabilities(data: list[OSV_Component]) -> list[OSV_Vulnerability]:
    """The vulnerabilities of all components of a scan, deduplicated by id, keeping the newest
    modification date, so that the cache is not refreshed with an older one."""
    newest: dict[str, OSV_Vulnerability] = {}
    for osv_component in data:
        for vulnerability in osv_component.vulnerabilities:
            known = newest.get(vulnerability.id)
            if known is None or vulnerability.modified > known.modified:
                newest[vulnerability.id] = vulnerability
    return sorted(newest.values(), key=lambda vulnerability: vulnerability.id)


def _get_dhi_osv_ecosystem(parsed_purl: PackageURL) -> Optional[str]:
    """The OSV ecosystems of Docker Hardened Images are e.g. "Docker Hardened Images:Debian:13". The release
    is needed, because the fixed versions can differ between the releases. It is taken from the qualifier
    "distro" of the purl, e.g. "dhi-13". Without it, the ecosystem is a prefix that matches all releases."""
    if parsed_purl.namespace != OSV_DOCKER_HARDENED_IMAGES_PURL_NAMESPACE:
        return None

    distribution = OSV_Docker_Hardened_Images_Distributions.get(parsed_purl.type)
    if not distribution:
        return None

    osv_ecosystem = f"{OSV_DOCKER_HARDENED_IMAGES}:{distribution}"
    distro = parsed_purl.qualifiers.get("distro") if isinstance(parsed_purl.qualifiers, dict) else None
    release = re.match(OSV_Docker_Hardened_Images_Releases[parsed_purl.type], distro or "")
    return f"{osv_ecosystem}:{release.group(1)}" if release else osv_ecosystem


def _get_source_package(parsed_purl: PackageURL, osv_ecosystem: Optional[str]) -> tuple[str, str]:
    """The name and version of the source package, if the OSV ecosystem lists source packages. SBOM generators
    like Syft write it into the qualifier "upstream" of the purl, as "<name>" or, if its version differs from
    the version of the binary package, as "<name>@<version>". Both are empty if they are not known or if the
    source package is the kernel."""
    distribution = (osv_ecosystem or "").split(":", 1)[0]
    if distribution not in OSV_Source_Package_Distributions.get(parsed_purl.type, frozenset()):
        return "", ""

    upstream = parsed_purl.qualifiers.get("upstream") if isinstance(parsed_purl.qualifiers, dict) else None
    name, _, version = (upstream or "").partition("@")

    # The kernel has thousands of vulnerabilities, but its source package is mostly found for headers, e.g.
    # "linux-libc-dev". Alpine is not included, its "linux-pam" is the PAM library and not a kernel.
    if parsed_purl.type == "deb" and (name == "linux" or name.startswith("linux-")):
        return "", ""

    return (name, version) if name else ("", "")


def _get_affected_source_package(parsed_purl: PackageURL, affected: dict) -> tuple[str, str]:
    """The name and version of the source package, both are empty if the affected package is not the source package."""
    package = affected["package"]
    source_name, source_version = _get_source_package(parsed_purl, package["ecosystem"])
    return (source_name, source_version) if package["name"] == source_name else ("", "")
