from json import dumps
from typing import Any, Optional

from application.core.models import Branch, Observation, Product
from application.core.types import Severity
from application.import_observations.parsers.base_parser import (
    BaseFileParser,
    BaseParser,
)
from application.import_observations.types import Parser_Filetype, Parser_Type

# Cipher suites, curves and signature algorithms recommended by either German BSI (TR-02102-2, version 2026-01)
# or TLSRef (Server-Side TLS, version 6.0). DSA is left out, because NIST disallows it for signing.
TLS12_RECOMMENDED_CIPHERS = [
    "TLS_ECDHE_ECDSA_WITH_AES_128_CBC_SHA256",
    "TLS_ECDHE_ECDSA_WITH_AES_256_CBC_SHA384",
    "TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256",
    "TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384",
    "TLS_ECDHE_ECDSA_WITH_AES_128_CCM",
    "TLS_ECDHE_ECDSA_WITH_AES_256_CCM",
    "TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA256",
    "TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA384",
    "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256",
    "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384",
    "TLS_DHE_RSA_WITH_AES_128_CBC_SHA256",
    "TLS_DHE_RSA_WITH_AES_256_CBC_SHA256",
    "TLS_DHE_RSA_WITH_AES_128_GCM_SHA256",
    "TLS_DHE_RSA_WITH_AES_256_GCM_SHA384",
    "TLS_DHE_RSA_WITH_AES_128_CCM",
    "TLS_DHE_RSA_WITH_AES_256_CCM",
    "TLS_ECDHE_PSK_WITH_AES_128_CBC_SHA256",
    "TLS_ECDHE_PSK_WITH_AES_256_CBC_SHA384",
    "TLS_ECDHE_PSK_WITH_AES_128_GCM_SHA256",
    "TLS_ECDHE_PSK_WITH_AES_256_GCM_SHA384",
    "TLS_ECDHE_PSK_WITH_AES_128_CCM_SHA256",
    "TLS_DHE_PSK_WITH_AES_128_CBC_SHA256",
    "TLS_DHE_PSK_WITH_AES_256_CBC_SHA384",
    "TLS_DHE_PSK_WITH_AES_128_GCM_SHA256",
    "TLS_DHE_PSK_WITH_AES_256_GCM_SHA384",
    "TLS_DHE_PSK_WITH_AES_128_CCM",
    "TLS_DHE_PSK_WITH_AES_256_CCM",
    "TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256",
    "TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256",
]

TLS13_RECOMMENDED_CIPHERS = [
    "TLS_AES_128_GCM_SHA256",
    "TLS_AES_256_GCM_SHA384",
    "TLS_AES_128_CCM_SHA256",
    "TLS_CHACHA20_POLY1305_SHA256",
]

RECOMMENDED_ELLIPTIC_CURVES = [
    "BRAINPOOLP256R1TLS13",
    "BRAINPOOLP384R1TLS13",
    "BRAINPOOLP512R1TLS13",
    "BRAINPOOLP256R1",
    "BRAINPOOLP384R1",
    "BRAINPOOLP512R1",
    "SECP256R1",
    "PRIME256V1",  # equivalent to secp256r1 according to RFC 4492
    "SECP384R1",
    "SECP521R1",
    "FFDHE3072",
    "FFDHE4096",
    "X25519_ML_KEM_768",
    # BSI intends to recommend these two as soon as their RFC is adopted, which is RFC 10024
    "SECP256R1_ML_KEM_768",
    "SECP384R1_ML_KEM_1024",
    "X25519",
]

# Curves recommended by BSI or TLSRef, but deprecated by NIST as of 2026-12-30. NIST names only P-256 of them, the
# others are included because NIST deprecates curves smaller than 384 bits in general.
# The severity should be raised when NIST disallows the curves after 2027.
NIST_DEPRECATED_ELLIPTIC_CURVES = [
    "SECP256R1",
    "X25519",
    "BRAINPOOLP256R1",
]

MINIMUM_DH_KEY_SIZE = 2048  # according to TLSRef, BSI recommends 3000

RECOMMENDED_SIGNATURE_ALGORITHMS = [
    # RSA_SHA* (PKCS #1 v1.5) is left out, because BSI recommended it only until 2025
    "ECDSA_SHA256",
    "ECDSA_SHA384",
    "ECDSA_SHA512",
    "RSA_PSS_RSAE_SHA256",
    "RSA_PSS_RSAE_SHA384",
    "RSA_PSS_RSAE_SHA512",
    "RSA_PSS_PSS_SHA256",
    "RSA_PSS_PSS_SHA384",
    "RSA_PSS_PSS_SHA512",
    "ECDSA_SECP256R1_SHA256",
    "ECDSA_SECP384R1_SHA384",
    "ECDSA_SECP521R1_SHA512",
    "ECDSA_BRAINPOOLP256R1TLS13_SHA256",
    "ECDSA_BRAINPOOLP384R1TLS13_SHA384",
    "ECDSA_BRAINPOOLP512R1TLS13_SHA512",
]

BSI_LINK = "https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/Publications/TechGuidelines/TG02102/BSI-TR-02102-2.pdf?__blob=publicationFile&v=5"  # noqa: E501 pylint: disable=line-too-long
TLS_REF_LINK = "https://docs.tlsref.org"
NIST_LINK = "https://csrc.nist.gov/projects/crypto-transitions/timelines"


class CryptoLyzerParser(BaseParser, BaseFileParser):
    @classmethod
    def get_name(cls) -> str:
        return "CryptoLyzer"

    @classmethod
    def get_filetype(cls) -> str:
        return Parser_Filetype.FILETYPE_JSON

    @classmethod
    def get_type(cls) -> str:
        return Parser_Type.TYPE_DAST  # pylint: disable=duplicate-code

    def check_format(self, data: Any) -> bool:
        if (
            isinstance(data, dict)
            and data.get("target")
            and data.get("versions")
            and data.get("ciphers")
            and "curves" in data  # is None if the server supports neither ECDHE nor TLS 1.3
        ):
            return True
        return False

    def get_observations(self, data: dict, product: Product, branch: Optional[Branch]) -> tuple[list[Observation], str]:
        data = {key: value for key, value in data.items() if value is not None}

        observations = []

        observation = self.check_weak_protocols(data)
        if observation:
            observations.append(observation)

        observation = self.check_ciphers("tls1_2", "TLS 1.2", TLS12_RECOMMENDED_CIPHERS, data)
        if observation:
            observations.append(observation)
        observation = self.check_ciphers("tls1_3", "TLS 1.3", TLS13_RECOMMENDED_CIPHERS, data)
        if observation:
            observations.append(observation)

        observation = self.check_curves(data)
        if observation:
            observations.append(observation)

        observation = self.check_nist_deprecated_curves(data)
        if observation:
            observations.append(observation)

        observation = self.check_nist_deprecated_certificate_keys(data)
        if observation:
            observations.append(observation)

        observation = self.check_dh_key_size(data)
        if observation:
            observations.append(observation)

        observation = self.check_signature_algorithms(data)
        if observation:
            observations.append(observation)

        return observations, self.get_name()

    def check_weak_protocols(self, data: dict) -> Optional[Observation]:
        versions = data.get("versions", {}).get("versions", []).copy()
        if "tls1_2" in versions:
            versions.remove("tls1_2")
        if "tls1_3" in versions:
            versions.remove("tls1_3")

        if not versions:
            return None

        return self._create_observation(
            "Weak protocols detected",
            "**Weak protocols:**\n* " + "\n* ".join(versions),
            Severity.SEVERITY_HIGH,
            data.get("versions", {}),
            references=[BSI_LINK, TLS_REF_LINK],
        )

    def check_ciphers(
        self,
        protocol: str,
        protocol_name: str,
        recommended_cipher_suites: list[str],
        data: dict,
    ) -> Optional[Observation]:
        # BSI recommends CBC only together with encrypt-then-MAC, None means it is unknown
        cbc_recommended = data.get("extensions", {}).get("encrypt_then_mac_supported") is not False
        ciphers = data.get("ciphers", [])
        for cipher in ciphers:
            cipher_protocol = cipher.get("target", {}).get("proto_version")
            if protocol == cipher_protocol:
                unrecommended_cipher_suites = []
                cipher_suites = cipher.get("cipher_suites", {})
                for cipher_suite in cipher_suites:
                    if cipher_suite not in recommended_cipher_suites or (
                        "_CBC_" in cipher_suite and not cbc_recommended
                    ):
                        unrecommended_cipher_suites.append(cipher_suite)

                if unrecommended_cipher_suites:
                    description = "**Unrecommended cipher suites:**\n* " + "\n* ".join(unrecommended_cipher_suites)
                    # recommended cipher suites are only reported if they use CBC without encrypt-then-MAC
                    if any(cipher_suite in recommended_cipher_suites for cipher_suite in unrecommended_cipher_suites):
                        description += (
                            "\n\nCipher suites with CBC are only recommended with encrypt-then-MAC, "
                            "which the server does not support."
                        )

                    return self._create_observation(
                        "Unrecommended " + protocol_name + " cipher suites",
                        description,
                        Severity.SEVERITY_MEDIUM,
                        cipher,
                        references=[BSI_LINK, TLS_REF_LINK],
                    )

        return None

    def check_curves(
        self,
        data: dict,
    ) -> Optional[Observation]:
        curves = data.get("curves", {})
        unrecommended_curves = []
        inner_curves = curves.get("curves", {})
        for inner_curve in inner_curves:
            if inner_curve.upper() not in RECOMMENDED_ELLIPTIC_CURVES:
                unrecommended_curves.append(inner_curve)

        if not unrecommended_curves:
            return None

        return self._create_observation(
            "Unrecommended elliptic curves",
            "**Unrecommended elliptic curves:**\n* " + "\n* ".join(unrecommended_curves),
            Severity.SEVERITY_MEDIUM,
            curves,
            references=[BSI_LINK, TLS_REF_LINK],
        )

    def check_nist_deprecated_curves(self, data: dict) -> Optional[Observation]:
        curves = data.get("curves", {})
        deprecated_curves = [
            curve for curve in curves.get("curves", []) if curve.upper() in NIST_DEPRECATED_ELLIPTIC_CURVES
        ]

        if not deprecated_curves:
            return None

        return self._create_observation(
            "Elliptic curves deprecated by NIST",
            "**Elliptic curves deprecated by NIST, disallowed after 2027:**\n* " + "\n* ".join(deprecated_curves),
            Severity.SEVERITY_LOW,
            curves,
            references=[NIST_LINK],
        )

    def check_nist_deprecated_certificate_keys(self, data: dict) -> Optional[Observation]:
        pubkeys = data.get("pubkeys", {})
        deprecated_keys = []
        for pubkey in pubkeys.get("pubkeys", []):
            # newer versions of CryptoLyzer use other names and export the key size as an object instead of a number
            chain = pubkey.get("certificate_chain") or pubkey.get("tls_certificate_chain") or {}
            # only the first certificate belongs to the server, the others to certificate authorities
            for certificate in chain.get("items", [])[:1]:
                key_type = certificate.get("algorithm") or certificate.get("key_type")
                key_size = certificate.get("size") or certificate.get("key_size")
                if isinstance(key_size, dict):
                    key_size = key_size.get("value")

                key = f"{key_type} {key_size} bits"
                if key_type in ("ECDSA", "EDDSA") and key_size and key_size < 384 and key not in deprecated_keys:
                    deprecated_keys.append(key)

        if not deprecated_keys:
            return None

        return self._create_observation(
            "Certificate keys deprecated by NIST",
            "**Certificate keys deprecated by NIST, disallowed after 2027:**\n* " + "\n* ".join(deprecated_keys),
            Severity.SEVERITY_LOW,
            pubkeys,
            references=[NIST_LINK],
        )

    def check_dh_key_size(self, data: dict) -> Optional[Observation]:
        dhparams = data.get("dhparams", {})
        key_size = (dhparams.get("dhparam") or {}).get("key_size")
        if isinstance(key_size, dict):  # newer versions of CryptoLyzer export an object instead of a number
            key_size = key_size.get("value")

        if not key_size or key_size >= MINIMUM_DH_KEY_SIZE:
            return None

        return self._create_observation(
            "Weak Diffie-Hellman key size",
            f"**Diffie-Hellman key size:** {key_size} bits, should be at least {MINIMUM_DH_KEY_SIZE} bits",
            Severity.SEVERITY_MEDIUM,
            dhparams,
            references=[BSI_LINK, TLS_REF_LINK],
        )

    def check_signature_algorithms(
        self,
        data: dict,
    ) -> Optional[Observation]:
        signature_algorithms = data.get("sigalgos", {})
        unrecommended_signature_algorithms = []
        inner_signature_algorithms = signature_algorithms.get("sig_algos", {})
        for inner_signature_algorithm in inner_signature_algorithms:
            if inner_signature_algorithm.upper() not in RECOMMENDED_SIGNATURE_ALGORITHMS:
                unrecommended_signature_algorithms.append(inner_signature_algorithm)

        if not unrecommended_signature_algorithms:
            return None

        return self._create_observation(
            "Unrecommended signature algorithms",
            "**Unrecommended signature algorithms:**\n* " + "\n* ".join(unrecommended_signature_algorithms),
            Severity.SEVERITY_MEDIUM,
            signature_algorithms,
            references=[BSI_LINK, TLS_REF_LINK],
        )

    def _create_observation(
        self, title: str, description: str, severity: str, result: dict, *, references: list[str]
    ) -> Observation:
        observation = Observation(
            title=title,
            description=description,
            parser_severity=severity,
            origin_endpoint_url=self.get_endpoint_url(result.get("target", {})),
            scanner=self.get_name(),
        )
        observation.unsaved_evidences.append(["Result", dumps(result)])
        observation.unsaved_references = references

        return observation

    def get_endpoint_url(self, target: dict) -> str:
        hostname = target.get("address")
        port = target.get("port")
        endpoint_url = ""
        if hostname:
            endpoint_url = "https://" + hostname
            if port:
                endpoint_url += ":" + str(port)
        return endpoint_url
