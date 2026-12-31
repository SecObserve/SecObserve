import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from json import dumps
from typing import Any, Optional

from application.core.models import Branch, Observation, Product
from application.core.types import Severity
from application.crypto_assets.models import Crypto_Asset
from application.crypto_assets.types import Crypto_Component_Relation_Type
from application.import_observations.parsers.base_parser import (
    BaseFileParser,
    BaseParser,
)
from application.import_observations.types import Parser_Filetype, Parser_Type
from application.licenses.models import License_Component
from application.licenses.types import Component_Type

logger = logging.getLogger("secobserve.import_observations.cyclone_dx.dependencies")

type_mapping = {
    "application": Component_Type.TYPE_APPLICATION,
    "framework": Component_Type.TYPE_FRAMEWORK,
    "library": Component_Type.TYPE_LIBRARY,
    "container": Component_Type.TYPE_CONTAINER,
    "platform": Component_Type.TYPE_PLATFORM,
    "operating-system": Component_Type.TYPE_OPERATING_SYSTEM,
    "device": Component_Type.TYPE_DEVICE,
    "device-driver": Component_Type.TYPE_DEVICE_DRIVER,
    "firmware": Component_Type.TYPE_FIRMWARE,
    "file": Component_Type.TYPE_FILE,
    "machine-learning-model": Component_Type.TYPE_MACHINE_LEARNING_MODEL,
    "data": Component_Type.TYPE_DATA,
    "cryptographic-asset": Component_Type.TYPE_CRYPTOGRAPHIC_ASSET,
}


@dataclass
class Component:  # pylint: disable=too-many-instance-attributes
    bom_ref: str
    name: str
    version: str
    type: str
    purl: str
    cpe: str
    cyclonedx_bom_link: str
    url: str
    copyright: str
    json: dict[str, str]
    unsaved_declared_licenses: list[str]
    unsaved_concluded_licenses: list[str]


@dataclass
class Metadata:
    serial_number: str
    version: int
    scanner: str
    container_name: str
    container_tag: str
    container_digest: str
    file: str


class CycloneDXParser(BaseParser, BaseFileParser):
    def __init__(self) -> None:
        self.metadata = Metadata("", 1, "", "", "", "", "")
        self.components: dict[str, Component] = {}
        self.dependencies: dict[str, list[str]] = {}
        # Filled by get_license_components, used for the relations of crypto assets to other components
        self.license_components_by_ref: dict[str, License_Component] = {}

    @classmethod
    def get_name(cls) -> str:
        return "CycloneDX"

    @classmethod
    def get_filetype(cls) -> str:
        return Parser_Filetype.FILETYPE_JSON

    @classmethod
    def get_type(cls) -> str:
        return Parser_Type.TYPE_SCA

    @classmethod
    def sbom(cls) -> bool:
        return True

    def check_format(self, data: Any) -> bool:
        if isinstance(data, dict) and data.get("bomFormat") == "CycloneDX":
            return True
        return False

    def get_observations(self, data: dict, product: Product, branch: Optional[Branch]) -> tuple[list[Observation], str]:
        self.metadata = self._get_metadata(data)
        self.components = self._get_components(data)
        self.dependencies = self._get_dependencies(data)

        observations = self._create_observations(data)

        return observations, self.metadata.scanner

    def get_license_components(self, data: dict) -> tuple[list[License_Component], str]:
        self.metadata = self._get_metadata(data)
        if not self.components:
            self.components = self._get_components(data)
        if not self.dependencies:
            self.dependencies = self._get_dependencies(data)

        components = []

        for component in self.components.values():
            if component.type == Component_Type.TYPE_CRYPTOGRAPHIC_ASSET:
                # Cryptographic assets are imported by get_crypto_assets, they don't have licenses
                continue

            observation_component_dependencies = self._get_component_dependencies(
                component.bom_ref, self.components, self.dependencies
            )
            model_component = License_Component(
                component_name=component.name,
                component_version=component.version,
                component_type=component.type,
                component_purl=self._get_license_component_purl(component),
                component_cpe=component.cpe,
                component_cyclonedx_bom_link=component.cyclonedx_bom_link,
                component_dependencies=observation_component_dependencies,
                component_url=component.url,
                component_copyright=component.copyright,
            )
            model_component.unsaved_declared_licenses = component.unsaved_declared_licenses
            model_component.unsaved_concluded_licenses = component.unsaved_concluded_licenses

            self._add_license_component_evidence(component, model_component)
            components.append(model_component)
            if component.bom_ref:
                self.license_components_by_ref[component.bom_ref] = model_component

        return components, self.metadata.scanner

    def get_crypto_assets(self, data: dict) -> list[Crypto_Asset]:
        if not self.components:
            self.components = self._get_components(data)

        crypto_assets: dict[str, Crypto_Asset] = {}
        crypto_refs: dict[str, list[str]] = {}

        for bom_ref, component in self.components.items():
            if component.type != Component_Type.TYPE_CRYPTOGRAPHIC_ASSET:
                continue

            component_data: dict[str, Any] = component.json
            crypto_properties = dict(component_data.get("cryptoProperties") or {})
            certificate_properties = crypto_properties.get("certificateProperties") or {}
            material_properties = crypto_properties.get("relatedCryptoMaterialProperties") or {}
            if "value" in material_properties:
                # The value can be secret material, like a private key or a password
                material_properties = {key: value for key, value in material_properties.items() if key != "value"}
                crypto_properties["relatedCryptoMaterialProperties"] = material_properties
            occurrences = (component_data.get("evidence") or {}).get("occurrences") or []
            locations = {occurrence.get("location") for occurrence in occurrences if occurrence.get("location")}

            algorithm_properties = crypto_properties.get("algorithmProperties") or {}
            algorithm = self._get_crypto_algorithm(certificate_properties or material_properties)
            # Keys and certificates are as quantum-safe as their algorithm
            nist_quantum_security_level = self._get_nist_quantum_security_level(component_data)
            if nist_quantum_security_level is None and algorithm:
                nist_quantum_security_level = self._get_nist_quantum_security_level(algorithm.json)

            crypto_assets[bom_ref] = Crypto_Asset(
                name=component.name,
                asset_type=crypto_properties.get("assetType") or "",
                material_type=material_properties.get("type") or "",
                primitive=algorithm_properties.get("primitive") or "",
                algorithm_family=algorithm_properties.get("algorithmFamily") or "",
                nist_quantum_security_level=nist_quantum_security_level,
                crypto_properties=dumps(crypto_properties, sort_keys=True),
                algorithm=algorithm.name if algorithm else "",
                key_size=self.get_int_or_none(material_properties.get("size")),
                not_valid_after=self._get_datetime_or_none(
                    certificate_properties.get("notValidAfter") or material_properties.get("expirationDate")
                ),
                locations="\n".join(sorted(locations)),
            )
            crypto_refs[bom_ref] = self._get_crypto_refs(crypto_properties)

        # Relations can only be resolved when all assets of the BOM are known
        for bom_ref, crypto_asset in crypto_assets.items():
            for crypto_ref in crypto_refs[bom_ref]:
                related_asset = crypto_assets.get(crypto_ref)
                if related_asset and related_asset is not crypto_asset:
                    crypto_asset.unsaved_related_assets.append(related_asset)

        self._add_dependency_relations(data, crypto_assets)

        return list(crypto_assets.values())

    def _add_dependency_relations(self, data: dict, crypto_assets: dict[str, Crypto_Asset]) -> None:
        # Relations from the dependency graph: crypto assets that depend on other crypto assets,
        # and components that provide or use crypto assets. The components are only known
        # when license components have been imported before, otherwise only crypto relations are added.
        for dependency in data.get("dependencies") or []:
            ref = dependency.get("ref")
            if not isinstance(ref, str):
                continue
            from_asset = crypto_assets.get(ref)
            license_component = self.license_components_by_ref.get(ref)

            for depends_on_ref in dependency.get("dependsOn") or []:
                to_asset = crypto_assets.get(depends_on_ref) if isinstance(depends_on_ref, str) else None
                if not to_asset:
                    continue
                if from_asset:
                    if to_asset is not from_asset and to_asset not in from_asset.unsaved_related_assets:
                        from_asset.unsaved_related_assets.append(to_asset)
                elif license_component:
                    to_asset.unsaved_component_relations.append(
                        (Crypto_Component_Relation_Type.TYPE_USES, license_component)
                    )

            if not license_component:
                continue
            for provides_ref in dependency.get("provides") or []:
                provided_asset = crypto_assets.get(provides_ref) if isinstance(provides_ref, str) else None
                if provided_asset:
                    provided_asset.unsaved_component_relations.append(
                        (Crypto_Component_Relation_Type.TYPE_PROVIDES, license_component)
                    )

    def _get_crypto_refs(self, crypto_properties: dict[str, Any]) -> list[str]:
        refs: list[Any] = []

        for properties_name in (
            "algorithmProperties",
            "certificateProperties",
            "relatedCryptoMaterialProperties",
            "protocolProperties",
        ):
            properties = crypto_properties.get(properties_name) or {}
            # CycloneDX 1.7
            refs += [asset.get("ref") for asset in properties.get("relatedCryptographicAssets") or []]
            # CycloneDX 1.6, deprecated in 1.7
            refs += [properties.get(name) for name in ("signatureAlgorithmRef", "subjectPublicKeyRef", "algorithmRef")]
            refs += properties.get("cryptoRefArray") or []
            for cipher_suite in properties.get("cipherSuites") or []:
                refs += cipher_suite.get("algorithms") or []
            # CycloneDX 1.6: lists of bom-refs, 1.7: objects with an algorithm reference
            for transforms in (properties.get("ikev2TransformTypes") or {}).values():
                if isinstance(transforms, list):
                    refs += [
                        transform.get("algorithm") if isinstance(transform, dict) else transform
                        for transform in transforms
                    ]
            refs.append((properties.get("securedBy") or {}).get("algorithmRef"))

        return list(dict.fromkeys(ref for ref in refs if ref and isinstance(ref, str)))

    def _get_crypto_algorithm(self, properties: dict[str, Any]) -> Optional[Component]:
        # CycloneDX 1.6 references the algorithm directly, 1.7 in the list of related assets.
        # The type of a related asset is free text, so the asset type of the referenced asset decides.
        refs = [properties.get("signatureAlgorithmRef"), properties.get("algorithmRef")]
        refs += [related_asset.get("ref") for related_asset in properties.get("relatedCryptographicAssets") or []]

        for ref in refs:
            algorithm = self.components.get(ref) if ref and isinstance(ref, str) else None
            if not algorithm:
                continue
            algorithm_data: dict[str, Any] = algorithm.json
            if (algorithm_data.get("cryptoProperties") or {}).get("assetType") == "algorithm":
                return algorithm

        return None

    def _get_nist_quantum_security_level(self, component_data: dict[str, Any]) -> Optional[int]:
        algorithm_properties = (component_data.get("cryptoProperties") or {}).get("algorithmProperties") or {}
        level = algorithm_properties.get("nistQuantumSecurityLevel")
        # Not get_int_or_none, because 0 is a valid level: not quantum-safe
        return level if isinstance(level, int) and not isinstance(level, bool) and 0 <= level <= 6 else None

    def _get_datetime_or_none(self, value: Any) -> Optional[datetime]:
        if not value or not isinstance(value, str):
            return None
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)

    def _add_license_component_evidence(
        self,
        component: Component,
        license_component: License_Component,
    ) -> None:
        evidence = []
        evidence.append("Component")
        evidence.append(dumps(component.json))
        license_component.unsaved_evidences.append(evidence)

    def _get_components(self, data: dict) -> dict[str, Component]:
        components_dict: dict[str, Component] = {}
        components_list: list[Component] = []

        root_components = self._get_root_component_with_subs(data)
        components_list.extend(root_components)

        sbom_components = data.get("components") or []
        for sbom_component in sbom_components:
            components = self._get_sbom_component_with_subs(sbom_component)
            components_list.extend(components)

        for component in components_list:
            # bom-ref is optional, components without one are still needed for the license list
            components_dict[component.bom_ref or f"__no_bom_ref_{len(components_dict)}"] = component

        return components_dict

    def _get_root_component_with_subs(self, data: dict) -> list[Component]:
        metadata_component = (data.get("metadata") or {}).get("component")
        if not metadata_component:
            return []

        return self._get_sbom_component_with_subs(metadata_component)

    def _get_sbom_component_with_subs(self, component_data: dict[str, Any]) -> list[Component]:
        components: list[Component] = [self._get_component(component_data)]

        for sub_component in component_data.get("components") or []:
            components.extend(self._get_sbom_component_with_subs(sub_component))

        return components

    def _get_component(self, component_data: dict[str, Any]) -> Component:
        bom_ref = component_data.get("bom-ref") or ""

        declared_licenses: list[str] = []
        concluded_licenses: list[str] = []
        # CycloneDX 1.7 allows any mix of license objects and expressions in one list
        for my_license in component_data.get("licenses") or []:
            license_data = my_license if my_license.get("expression") else my_license.get("license") or {}
            component_license = license_data.get("expression") or license_data.get("id") or license_data.get("name")
            if not component_license:
                continue

            target = concluded_licenses if license_data.get("acknowledgement") == "concluded" else declared_licenses
            if component_license not in target:
                target.append(component_license)

        bom_link = ""
        if self.metadata.serial_number and bom_ref:
            bom_link = f"urn:cdx:{self.metadata.serial_number}/{str(self.metadata.version)}#{bom_ref}"

        return Component(
            bom_ref=bom_ref,
            name=component_data.get("name") or "",
            version=component_data.get("version") or "",
            type=type_mapping.get(component_data.get("type") or "", ""),
            purl=component_data.get("purl") or "",
            cpe=component_data.get("cpe") or "",
            cyclonedx_bom_link=bom_link,
            url=self._get_component_url(component_data),
            copyright=self._get_component_copyright(component_data),
            json=component_data,
            unsaved_declared_licenses=declared_licenses,
            unsaved_concluded_licenses=concluded_licenses,
        )

    def _get_license_component_purl(self, component: Component) -> str:
        component_data: dict[str, Any] = component.json
        properties = {
            component_property.get("name"): component_property.get("value") or ""
            for component_property in component_data.get("properties") or []
        }

        source_version = properties.get("aquasecurity:trivy:SrcVersion", "")
        source_release = properties.get("aquasecurity:trivy:SrcRelease")
        source_epoch = properties.get("aquasecurity:trivy:SrcEpoch")
        if source_version and source_release:
            source_version = f"{source_version}-{source_release}"
        if source_version and source_epoch:
            source_version = f"{source_epoch}:{source_version}"

        return self.get_purl_with_source_package(
            component.purl, component.version, properties.get("aquasecurity:trivy:SrcName", ""), source_version
        )

    def _get_component_url(self, component_data: dict[str, Any]) -> str:
        for external_reference in component_data.get("externalReferences") or []:
            if external_reference.get("type") == "website" and external_reference.get("url"):
                return external_reference.get("url")
        return ""

    def _get_component_copyright(self, component_data: dict[str, Any]) -> str:
        component_copyright = (component_data.get("copyright") or "").strip()
        if component_copyright:
            return component_copyright

        # CycloneDX 1.5+ can contain the copyright texts found in the files of the component as evidence
        copyright_texts: list[str] = []
        for evidence_copyright in (component_data.get("evidence") or {}).get("copyright") or []:
            text = (evidence_copyright.get("text") or "").strip()
            if text and text not in copyright_texts:
                copyright_texts.append(text)
        return "\n".join(copyright_texts)

    def _create_observations(self, data: dict) -> list[Observation]:  # pylint: disable=too-many-locals
        observations = []

        for vulnerability in data.get("vulnerabilities") or []:
            vulnerability_id = vulnerability.get("id")
            if not vulnerability_id:
                continue
            cvss3_score, cvss3_vector = self._get_cvss(vulnerability, 3)
            cvss4_score, cvss4_vector = self._get_cvss(vulnerability, 4)
            severity = ""
            if not cvss3_score and not cvss4_score:
                severity = self._get_highest_severity(vulnerability)
            cwe = self._get_cwe(vulnerability)
            description = vulnerability.get("description")
            detail = vulnerability.get("detail")
            if detail:
                description = f"{description}\n\n{detail}" if description else detail
            recommendation = vulnerability.get("recommendation")
            for affected in vulnerability.get("affects") or []:
                ref = affected.get("ref")
                if ref and self.metadata.serial_number and ref.startswith(f"urn:cdx:{self.metadata.serial_number}/"):
                    ref = ref.split("#", 1)[-1]
                if ref:
                    component = self.components.get(ref)
                    if component:
                        title = vulnerability_id

                        observation_component_dependencies = self._get_component_dependencies(
                            ref, self.components, self.dependencies
                        )

                        observation = Observation(
                            title=title,
                            description=description,
                            recommendation=recommendation,
                            parser_severity=severity,
                            vulnerability_id=vulnerability_id,
                            vulnerability_id_aliases=self._get_aliases(vulnerability),
                            origin_component_name=component.name,
                            origin_component_version=component.version,
                            origin_component_type=component.type,
                            origin_component_purl=component.purl,
                            origin_component_cpe=component.cpe,
                            origin_component_cyclonedx_bom_link=component.cyclonedx_bom_link,
                            origin_component_dependencies=observation_component_dependencies,
                            origin_component_url=component.url,
                            cvss3_score=cvss3_score,
                            cvss3_vector=cvss3_vector,
                            cvss4_score=cvss4_score,
                            cvss4_vector=cvss4_vector,
                            cwe=cwe,
                            scanner=self.metadata.scanner,
                            origin_docker_image_name=self.metadata.container_name,
                            origin_docker_image_tag=self.metadata.container_tag,
                            origin_docker_image_digest=self.metadata.container_digest,
                            origin_source_file=self.metadata.file,
                        )

                        self._add_references(vulnerability, observation)

                        self._add_evidences(
                            vulnerability,
                            component,
                            observation,
                        )

                        observations.append(observation)

        return observations

    def _get_metadata(self, data: dict) -> Metadata:  # pylint: disable=too-many-branches
        scanner = ""
        container_name = ""
        container_tag = ""
        container_digest = ""
        file = ""

        serial_number = data.get("serialNumber") or ""
        if serial_number.startswith("urn:uuid:"):
            serial_number = serial_number.replace("urn:uuid:", "")
        else:
            serial_number = ""

        metadata = data.get("metadata") or {}
        tools = metadata.get("tools")
        if tools:
            if isinstance(tools, dict):
                components_or_services = tools.get("components")
                if not components_or_services:
                    components_or_services = tools.get("services")
                if components_or_services:
                    scanner = components_or_services[0].get("name") or ""
                    version = components_or_services[0].get("version")
                    if version:
                        scanner += " / " + version

            if isinstance(tools, list):
                scanner = tools[0].get("name") or ""
                version = tools[0].get("version")
                if version:
                    scanner += " / " + version

        metadata_component = metadata.get("component") or {}
        component_type = metadata_component.get("type")
        component_name = metadata_component.get("name") or ""
        component_version = metadata_component.get("version") or ""
        if component_type == "container":
            container_name = component_name
            if component_version and component_version.startswith("sha256:"):
                container_digest = component_version
            elif component_version:
                container_tag = component_version
        if component_type == "file":
            file = component_name

        return Metadata(
            serial_number=serial_number,
            version=data.get("version") or 1,
            scanner=scanner,
            container_name=container_name,
            container_tag=container_tag,
            container_digest=container_digest,
            file=file,
        )

    def _get_cvss(self, vulnerability: dict, version: int) -> tuple[Optional[float], str]:
        ratings = vulnerability.get("ratings")
        if ratings:
            cvss_score = 0
            cvss_vector = ""
            for rating in ratings:
                method = rating.get("method")
                if method and method.lower().startswith(f"cvssv{str(version)}"):
                    current_cvss_score = rating.get("score") or 0
                    if current_cvss_score > cvss_score:
                        cvss_score = current_cvss_score
                        cvss_vector = rating.get("vector") or ""
                        if version == 3 and cvss_vector and not cvss_vector.startswith("CVSS:"):
                            # "CVSSv3" is 3.0 in the spec, "CVSSv30" is used by JFrog Xray
                            prefix = "CVSS:3.0/" if method.lower() in ("cvssv3", "cvssv30") else "CVSS:3.1/"
                            cvss_vector = prefix + cvss_vector
                        elif version == 4 and cvss_vector and not cvss_vector.startswith("CVSS:"):
                            cvss_vector = "CVSS:4.0/" + cvss_vector
            if cvss_score > 0:
                return cvss_score, cvss_vector
        return None, ""

    def _get_highest_severity(self, vulnerability: dict) -> str:
        current_severity = Severity.SEVERITY_UNKNOWN
        current_numerical_severity = 999
        ratings = vulnerability.get("ratings")
        if ratings:
            for rating in ratings:
                severity = (rating.get("severity") or Severity.SEVERITY_UNKNOWN).capitalize()
                if severity == "Info":
                    severity = Severity.SEVERITY_NONE
                numerical_severity = Severity.NUMERICAL_SEVERITIES.get(severity)
                if numerical_severity and numerical_severity < current_numerical_severity:
                    current_severity = severity
                    current_numerical_severity = numerical_severity
        return current_severity

    def _get_cwe(self, vulnerability: dict) -> Optional[str]:
        cwes = vulnerability.get("cwes")
        if cwes:
            return cwes[0]

        return None

    def _get_aliases(self, vulnerability: dict) -> str:
        aliases = []
        references = vulnerability.get("references") or []
        for reference in references:
            reference_id = reference.get("id")
            if reference_id and reference_id != vulnerability.get("id") and reference_id not in aliases:
                aliases.append(reference_id)
        if aliases:
            return ", ".join(aliases)
        return ""

    def _add_references(self, vulnerability: dict, observation: Observation) -> None:
        advisories = vulnerability.get("advisories")
        if advisories:
            for advisory in advisories:
                url = advisory.get("url")
                if url:
                    observation.unsaved_references.append(url)

    def _add_evidences(
        self,
        vulnerability: dict,
        component: Component,
        observation: Observation,
    ) -> None:
        evidence = []
        evidence.append("Vulnerability")
        evidence.append(dumps(vulnerability))
        observation.unsaved_evidences.append(evidence)

        evidence = []
        evidence.append("Component")
        evidence.append(dumps(component.json))
        observation.unsaved_evidences.append(evidence)

    def _get_dependencies(self, data: dict) -> dict[str, list[str]]:
        dependency_dict: dict[str, list[str]] = {}

        for dependency in data.get("dependencies") or []:
            for dependency_key in dependency.get("dependsOn") or []:
                if dependency_key not in dependency_dict:
                    dependency_dict[dependency_key] = [dependency.get("ref")]
                else:
                    dependency_dict[dependency_key].append(dependency.get("ref"))

        return dependency_dict

    def _get_component_dependencies(
        self,
        component_bom_ref: str,
        component_dict: dict[str, Component],
        dependency_dict: dict[str, list[str]],
    ) -> str:
        dependencies: set[str] = set()
        self._get_dependencies_recursive(component_bom_ref, component_dict, dependency_dict, dependencies)

        return "\n".join(sorted(dependencies))

    def _get_dependencies_recursive(
        self,
        component_bom_ref: str,
        component_dict: dict[str, Component],
        dependency_dict: dict[str, list[str]],
        dependencies: set[str],
    ) -> None:
        if component_bom_ref in dependency_dict.keys():
            for dependency_id in dependency_dict[component_bom_ref]:
                translated_dependency_id = self._translate_package_id(dependency_id, component_dict)
                translated_package_id = self._translate_package_id(component_bom_ref, component_dict)
                dependency = f"{translated_dependency_id} --> {translated_package_id}"
                if dependency not in dependencies:
                    dependencies.add(dependency)
                    self._get_dependencies_recursive(dependency_id, component_dict, dependency_dict, dependencies)

    def _translate_package_id(self, component_bom_ref: str, component_dict: dict[str, Component]) -> str:
        component = component_dict.get(component_bom_ref)
        if not component:
            logger.warning("Component with BOM ref %s not found", component_bom_ref)
            return ""

        if component.version:
            return f"{component.name}:{component.version}"

        return component.name
