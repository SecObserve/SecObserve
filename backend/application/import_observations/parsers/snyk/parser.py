import re
from dataclasses import dataclass
from json import dumps
from typing import Any, Optional

from packageurl import PackageURL
from rest_framework.exceptions import ValidationError

from application.core.models import Branch, Observation, Product
from application.core.types import Severity
from application.import_observations.parsers.base_parser import (
    BaseFileParser,
    BaseParser,
)
from application.import_observations.types import (
    ExtendedSemVer,
    Parser_Filetype,
    Parser_Type,
)

SEVERITIES = {
    "critical": Severity.SEVERITY_CRITICAL,
    "high": Severity.SEVERITY_HIGH,
    "medium": Severity.SEVERITY_MEDIUM,
    "low": Severity.SEVERITY_LOW,
    "none": Severity.SEVERITY_NONE,
}

# Package managers of Snyk that are not mentioned have no unambiguous purl type
PURL_TYPES = {
    "cocoapods": "cocoapods",
    "composer": "composer",
    "golang": "golang",
    "golangdep": "golang",
    "gomodules": "golang",
    "gradle": "maven",
    "hex": "hex",
    "maven": "maven",
    "npm": "npm",
    "nuget": "nuget",
    "paket": "nuget",
    "pip": "pypi",
    "pnpm": "npm",
    "poetry": "pypi",
    "rubygems": "gem",
    "sbt": "maven",
    "uv": "pypi",
    "yarn": "npm",
}
LINUX_PURL_TYPES = ("apk", "deb", "rpm")

DOCKER_IMAGE_PREFIX = "docker-image|"
DOCKER_ARCHIVE_PREFIXES = ("docker-archive:", "oci-archive:", "kaniko-archive:")

SNYK_VULNERABILITY_URL = "https://security.snyk.io/vuln/"


@dataclass(frozen=True)
class Origin:
    component_name: str
    component_version: str
    source_file: str
    docker_image_name: str
    docker_image_tag: str
    docker_image_digest: str


@dataclass
class Issue:
    vulnerability: dict
    package_manager: str


class SnykParser(BaseParser, BaseFileParser):
    @classmethod
    def get_name(cls) -> str:
        return "Snyk"

    @classmethod
    def get_filetype(cls) -> str:
        return Parser_Filetype.FILETYPE_JSON

    @classmethod
    def get_type(cls) -> str:
        return Parser_Type.TYPE_SCA

    def check_format(self, data: Any) -> bool:
        # One project is written as an object, several projects are written as a list
        results = data if isinstance(data, list) else [data]
        return bool(results) and all(self._is_test_result(result) or self._is_error(result) for result in results)

    def get_observations(self, data: Any, product: Product, branch: Optional[Branch]) -> tuple[list[Observation], str]:
        results = data if isinstance(data, list) else [data]
        self._check_errors(results)

        # Snyk repeats a vulnerability for every dependency path, all paths are merged into one observation
        issue_groups: dict[tuple[str, Origin], list[Issue]] = {}
        for result in results:
            docker_image = self._get_docker_image(result)
            # Application dependencies of a container image are written as separate projects
            for project in [result] + (result.get("applications") or []):
                for vulnerability in project.get("vulnerabilities") or []:
                    if not isinstance(vulnerability.get("name"), str):
                        raise ValidationError("Snyk results with grouped issues (--group-issues) are not supported")
                    if vulnerability.get("type") == "license":
                        # Licenses are handled by the license management of SecObserve
                        continue
                    origin = Origin(
                        self._get_component_name(vulnerability["name"], vulnerability),
                        vulnerability.get("version") or "",
                        project.get("displayTargetFile") or project.get("targetFile") or "",
                        *docker_image,
                    )
                    issue = Issue(vulnerability, project.get("packageManager") or "")
                    issue_groups.setdefault((self._get_title(vulnerability), origin), []).append(issue)

        observations = [
            self._create_observation(title, origin, issues) for (title, origin), issues in issue_groups.items()
        ]

        return observations, self.get_name()

    def _is_test_result(self, result: Any) -> bool:
        return (
            isinstance(result, dict)
            and isinstance(result.get("vulnerabilities"), list)
            and isinstance(result.get("ok"), bool)
            and "dependencyCount" in result
            # "snyk iac test" writes an empty list of vulnerabilities and has its issues in another attribute
            and "infrastructureAsCodeIssues" not in result
        )

    def _is_error(self, result: Any) -> bool:
        return (
            isinstance(result, dict)
            and result.get("ok") is False
            and isinstance(result.get("error"), str)
            and "path" in result
            and "infrastructureAsCodeIssues" not in result
        )

    def _check_errors(self, results: list[dict]) -> None:
        # Importing an incomplete result would set the observations of the failed projects to resolved
        errors = [
            f"Snyk could not test {result.get('path')}: {result['error']}"
            for project in results
            for result in [project] + (project.get("applications") or [])
            if self._is_error(result)
        ]
        if errors:
            raise ValidationError(errors)

    def _create_observation(self, title: str, origin: Origin, issues: list[Issue]) -> Observation:
        # Different Snyk vulnerabilities can have the same CVE, the one with the highest severity is leading
        issue = min(issues, key=lambda issue: Severity.NUMERICAL_SEVERITIES[self._get_severity(issue.vulnerability)])
        vulnerability = issue.vulnerability

        observation = Observation(
            title=title,
            description=self._get_description(title, vulnerability),
            recommendation=self._get_recommendation(origin, vulnerability, issues),
            parser_severity=self._get_severity(vulnerability),
            vulnerability_id=title,
            vulnerability_id_aliases=self._get_aliases(title, issues),
            origin_component_name=origin.component_name,
            origin_component_version=origin.component_version,
            origin_component_purl=self._get_purl(origin, issue),
            origin_component_dependencies=self._get_dependencies(issues),
            origin_docker_image_name=origin.docker_image_name,
            origin_docker_image_tag=origin.docker_image_tag,
            origin_docker_image_digest=origin.docker_image_digest,
            origin_source_file=origin.source_file,
            cvss3_vector=vulnerability.get("CVSSv3") or "",
            cvss4_vector=self._get_cvss4_vector(vulnerability),
            cwe=self._get_cwe(vulnerability),
            scanner=self.get_name(),
        )
        # The references of the leading vulnerability come first
        observation.unsaved_references = self._get_references(
            [vulnerability] + [issue.vulnerability for issue in issues]
        )
        observation.unsaved_evidences.append(["Vulnerability", dumps(vulnerability)])

        return observation

    def _is_linux_package(self, vulnerability: dict) -> bool:
        # The package manager of Linux packages is the distribution with its release, e.g. "debian:12"
        return ":" in (vulnerability.get("packageManager") or "")

    def _get_title(self, vulnerability: dict) -> str:
        cves = self._get_identifiers(vulnerability, "CVE")
        return cves[0] if len(cves) == 1 else vulnerability["id"]

    def _get_identifiers(self, vulnerability: dict, identifier_type: str) -> list[str]:
        return (vulnerability.get("identifiers") or {}).get(identifier_type) or []

    def _get_aliases(self, title: str, issues: list[Issue]) -> str:
        aliases: set[str] = set()
        for issue in issues:
            aliases.add(issue.vulnerability["id"])
            aliases.update(issue.vulnerability.get("alternativeIds") or [])
            aliases.update(self._get_identifiers(issue.vulnerability, "CVE"))
            aliases.update(self._get_identifiers(issue.vulnerability, "GHSA"))
        return ", ".join(sorted(aliases - {title}))

    def _get_severity(self, vulnerability: dict) -> str:
        # Not calculated from CVSS, because the severity of Snyk takes the rating of the Linux distribution
        # and the severity changes by policies of the organization into account
        return SEVERITIES.get(vulnerability.get("severity") or "", Severity.SEVERITY_UNKNOWN)

    def _get_cvss4_vector(self, vulnerability: dict) -> str:
        for cvss_source in vulnerability.get("cvssSources") or []:
            vector = cvss_source.get("vector") or ""
            if cvss_source.get("assigner") == "Snyk" and vector.startswith("CVSS:4"):
                return vector
        return ""

    def _get_cwe(self, vulnerability: dict) -> Optional[int]:
        cwes = self._get_identifiers(vulnerability, "CWE")
        return self.get_int_or_none(cwes[0].removeprefix("CWE-")) if cwes else None

    def _get_description(self, title: str, vulnerability: dict) -> str:
        exploit = vulnerability.get("exploit")
        description_parts = [
            vulnerability["title"] if vulnerability["title"] != title else "",
            f"**Exploit maturity:** {exploit}" if exploit and exploit != "Not Defined" else "",
            vulnerability.get("description") or "",
        ]
        return "\n\n".join(part for part in description_parts if part)

    def _get_recommendation(self, origin: Origin, vulnerability: dict, issues: list[Issue]) -> str:
        recommendations = []

        fixed_versions = self._get_fixed_versions(origin.component_version, vulnerability)
        if fixed_versions:
            # This wording is needed to calculate the update impact score, if there is more than one version
            recommendations.append(f"Upgrade {origin.component_name} to version {' or '.join(fixed_versions)}")

        upgrades: set[str] = set()
        for issue in issues:
            dependency_path = issue.vulnerability.get("from") or []
            upgrade_path = issue.vulnerability.get("upgradePath") or []
            # The first element is the project itself, elements without an upgrade are False
            if len(dependency_path) > 2 and len(upgrade_path) > 1 and upgrade_path[1]:
                if upgrade_path[1] != dependency_path[1]:
                    upgrades.add(f"Upgrade the direct dependency `{dependency_path[1]}` to `{upgrade_path[1]}`")
        recommendations.extend(sorted(upgrades))

        return "\n\n".join(recommendations)

    def _get_fixed_versions(self, component_version: str, vulnerability: dict) -> list[str]:
        if vulnerability.get("nearestFixedInVersion"):
            return [vulnerability["nearestFixedInVersion"]]

        # There is one fixed version per maintained release line, the next one after the current version is needed
        fixed_versions = vulnerability.get("fixedIn") or []
        current_semver = ExtendedSemVer.parse(component_version)
        newer_versions: list[tuple[ExtendedSemVer, str]] = []
        for fixed_version in fixed_versions:
            fixed_semver = ExtendedSemVer.parse(fixed_version)
            if not current_semver or not fixed_semver:
                # Not a semantic version, e.g. "2.10.5.1" or "3.2.6.RELEASE", only the numbers are compared
                current_release = self._get_release(component_version)
                return [version for version in fixed_versions if self._get_release(version) >= current_release]
            if fixed_semver > current_semver:
                newer_versions.append((fixed_semver, fixed_version))
        if not current_semver or not newer_versions:
            return []

        # The same release can have several variants, e.g. "30.0-android" and "30.0-jre" for "29.0-jre"
        next_release = min(semver.semver.finalize_version() for semver, _ in newer_versions)
        variants = [item for item in newer_versions if item[0].semver.finalize_version() == next_release]
        same_variant = [
            version for semver, version in variants if semver.semver.prerelease == current_semver.semver.prerelease
        ]
        return same_variant or [version for _, version in variants]

    def _get_release(self, version: str) -> list[int]:
        match = re.match(r"v?(\d+(?:\.\d+)*)", version)
        return [int(number) for number in match[1].split(".")] if match else []

    def _get_component_name(self, name: str, vulnerability: dict) -> str:
        # Linux packages are named "<source package>/<binary package>", if they have a source package
        return name.rpartition("/")[2] if self._is_linux_package(vulnerability) else name

    def _get_purl(self, origin: Origin, issue: Issue) -> str:
        package_manager = issue.vulnerability.get("packageManager") or issue.package_manager

        if self._is_linux_package(issue.vulnerability):
            if issue.package_manager not in LINUX_PURL_TYPES:
                return ""
            distribution, _, release = package_manager.partition(":")
            version = origin.component_version
            qualifiers = {"distro": f"{distribution}-{release}"}
            if issue.package_manager == "rpm" and ":" in version:
                # Snyk writes "<epoch>:<version>-<release>", but the epoch is a qualifier in the purl of RPM packages
                qualifiers["epoch"], _, version = version.partition(":")
            return PackageURL(
                type=issue.package_manager,
                # Snyk takes the ID of /etc/os-release, but the purls of Red Hat have another namespace
                namespace="redhat" if distribution == "rhel" else distribution,
                name=origin.component_name,
                version=version,
                qualifiers=qualifiers,
            ).to_string()

        purl_type = PURL_TYPES.get(package_manager)
        if not purl_type:
            return ""

        if purl_type == "cocoapods":
            # Subspecs are named "<pod>/<subspec>"
            name, _, subspec = origin.component_name.partition("/")
            return PackageURL(type=purl_type, name=name, version=origin.component_version, subpath=subspec).to_string()

        namespace, _, name = origin.component_name.rpartition(":" if purl_type == "maven" else "/")
        version = origin.component_version
        if purl_type == "golang":
            # Snyk removes the "v", but not for binaries in containers, and writes "#<commit>" without a version
            version = f"v{version.removeprefix('v')}" if version.removeprefix("v")[:1].isdigit() else ""
        return PackageURL(type=purl_type, namespace=namespace, name=name, version=version).to_string()

    def _get_dependencies(self, issues: list[Issue]) -> str:
        dependencies: set[str] = set()
        for issue in issues:
            packages = []
            for index, package in enumerate(issue.vulnerability.get("from") or []):
                package = package.removeprefix(DOCKER_IMAGE_PREFIX)
                name, separator, version = package.rpartition("@")
                if not separator or not name:
                    # There is no version, the "@" can belong to the scope of a npm package
                    name, version = package, ""
                if index > 0:
                    name = self._get_component_name(name, issue.vulnerability)
                packages.append(f"{name}:{version}" if version and version != "*" else name)
            dependencies.update(f"{parent} --> {child}" for parent, child in zip(packages, packages[1:]))
        return "\n".join(sorted(dependencies))

    def _get_docker_image(self, result: dict) -> tuple[str, str, str]:
        if "docker" not in result:
            return "", "", ""

        project_name = result.get("projectName") or ""
        path = result.get("path") or ""
        # Snyk appends everything after the first slash of the project name to the path
        path_suffix = project_name.partition("/")[2]
        if path_suffix:
            path = path.removesuffix(f"/{path_suffix}")

        if path.startswith(DOCKER_ARCHIVE_PREFIXES) or path.endswith(".tar"):
            return project_name.removeprefix(DOCKER_IMAGE_PREFIX), "", ""

        name, _, digest = path.partition("@")
        name_without_tag, _, tag = name.rpartition(":")
        if name_without_tag and "/" not in tag:
            return name_without_tag, tag, digest
        # There is no tag, a colon belongs to the port of the registry
        return name, "", digest

    def _get_references(self, vulnerabilities: list[dict]) -> list[str]:
        references = []
        for vulnerability in vulnerabilities:
            references.append(f"{SNYK_VULNERABILITY_URL}{vulnerability['id']}")
            references += [reference.get("url") for reference in vulnerability.get("references") or []]
        return list(dict.fromkeys(reference for reference in references if reference))
