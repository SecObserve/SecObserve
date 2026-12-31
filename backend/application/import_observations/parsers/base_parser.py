from typing import Any, Optional

from packageurl import PackageURL

from application.core.models import Branch, Observation, Product
from application.crypto_assets.models import Crypto_Asset
from application.import_observations.models import Api_Configuration
from application.licenses.models import License_Component


class BaseParser:
    @classmethod
    def get_name(cls) -> str:
        raise NotImplementedError("get_name() must be overridden")

    @classmethod
    def get_type(cls) -> str:
        raise NotImplementedError("get_type() must be overridden")

    def get_observations(self, data: Any, product: Product, branch: Optional[Branch]) -> tuple[list[Observation], str]:
        raise NotImplementedError("get_observations() must be overridden")

    def get_license_components(
        self, data: Any  # pylint: disable=unused-argument
    ) -> tuple[list[License_Component], str]:
        # data is used in the child classes
        return [], ""

    def get_crypto_assets(self, data: Any) -> list[Crypto_Asset]:  # pylint: disable=unused-argument
        # data is used in the child classes
        return []

    def get_int_or_none(self, value: Optional[str]) -> int | None:
        if value:
            try:
                return int(value)
            except Exception:
                return None
        else:
            return None

    def get_purl_with_source_package(self, purl: str, version: str, source_name: str, source_version: str) -> str:
        """Adds the source package of a Debian or Alpine package as the qualifier "upstream" to its purl, in the
        format of Syft: "<name>" or, if its version differs from the version of the package, "<name>@<version>".
        The OSV scan needs it, but e.g. Trivy exports the source package only outside of the purl."""
        if not source_name or not purl.startswith(("pkg:apk/", "pkg:deb/")):
            return purl

        try:
            parsed_purl = PackageURL.from_string(purl)
        except ValueError:
            return purl

        qualifiers = parsed_purl.qualifiers if isinstance(parsed_purl.qualifiers, dict) else {}
        upstream = source_name if source_version in ("", version) else f"{source_name}@{source_version}"
        if "upstream" in qualifiers or upstream == parsed_purl.name:
            return purl

        return PackageURL(
            type=parsed_purl.type,
            namespace=parsed_purl.namespace,
            name=parsed_purl.name,
            version=parsed_purl.version,
            qualifiers={**qualifiers, "upstream": upstream},
            subpath=parsed_purl.subpath,
        ).to_string()


class BaseAPIParser:
    def check_connection(self, api_configuration: Api_Configuration) -> tuple[bool, list[str], dict | list]:
        raise NotImplementedError("check_connection() must be overridden")


class BaseFileParser:
    @classmethod
    def get_filetype(cls) -> str:
        raise NotImplementedError("check_format() must be overridden")

    @classmethod
    def sbom(cls) -> bool:
        return False

    def check_format(self, data: Any) -> bool:
        raise NotImplementedError("check_format() must be overridden")
