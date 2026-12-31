from json import load
from os import path

from application.core.models import Observation, Product
from application.core.types import Severity
from application.import_observations.parsers.cryptolyzer.parser import CryptoLyzerParser
from application.import_observations.services.parser_detector import detect_parser
from unittests.base_test_case import ParserTestCase


class TestCryptolyzeParser(ParserTestCase):
    def test_no_observations(self):
        with open(path.dirname(__file__) + "/files/no_observations.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CryptoLyzer", parser.name)
            self.assertIsInstance(parser_instance, CryptoLyzerParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("CryptoLyzer", scanner)
            self.assertEqual(0, len(observations))

    def test_multiple_observations(self):
        with open(path.dirname(__file__) + "/files/multiple_observations.json") as testfile:
            parser = CryptoLyzerParser()
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CryptoLyzer", parser.name)
            self.assertIsInstance(parser_instance, CryptoLyzerParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("CryptoLyzer", scanner)
            self.assertEqual(5, len(observations))

            observation = observations[0]
            self.assertEqual("Unrecommended TLS 1.2 cipher suites", observation.title)
            self.assertEqual(
                "**Unrecommended cipher suites:**\n* ECDHE_RSA_WITH_AES_256_GCM_SHA384\n* ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256",
                observation.description,
            )
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)
            self.assertEqual("https://www.example.org:443", observation.origin_endpoint_url)
            self.assertEqual("CryptoLyzer", observation.scanner)
            self.assertEqual(
                "https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/Publications/TechGuidelines/TG02102/BSI-TR-02102-2.pdf?__blob=publicationFile&v=5",
                observation.unsaved_references[0],
            )
            self.assertEqual(
                "https://docs.tlsref.org",
                observation.unsaved_references[1],
            )
            self.assertEqual("Result", observation.unsaved_evidences[0][0])
            self.assertIn(
                "TLS_DHE_RSA_WITH_AES_128_GCM_SHA256",
                observation.unsaved_evidences[0][1],
            )

            observation = observations[1]
            self.assertEqual("Unrecommended TLS 1.3 cipher suites", observation.title)
            self.assertEqual(
                "**Unrecommended cipher suites:**\n* CHACHA20_POLY1305_SHA256",
                observation.description,
            )
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)
            self.assertEqual("https://www.example.org:443", observation.origin_endpoint_url)
            self.assertEqual("CryptoLyzer", observation.scanner)
            self.assertEqual(
                "https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/Publications/TechGuidelines/TG02102/BSI-TR-02102-2.pdf?__blob=publicationFile&v=5",
                observation.unsaved_references[0],
            )
            self.assertEqual(
                "https://docs.tlsref.org",
                observation.unsaved_references[1],
            )
            self.assertEqual("Result", observation.unsaved_evidences[0][0])
            self.assertIn("TLS_AES_128_GCM_SHA256", observation.unsaved_evidences[0][1])

            observation = observations[2]
            self.assertEqual("Unrecommended elliptic curves", observation.title)
            self.assertEqual(
                "**Unrecommended elliptic curves:**\n* X448",
                observation.description,
            )
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)
            self.assertEqual("https://www.example.org:443", observation.origin_endpoint_url)
            self.assertEqual("CryptoLyzer", observation.scanner)
            self.assertEqual(
                "https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/Publications/TechGuidelines/TG02102/BSI-TR-02102-2.pdf?__blob=publicationFile&v=5",
                observation.unsaved_references[0],
            )
            self.assertEqual(
                "https://docs.tlsref.org",
                observation.unsaved_references[1],
            )
            self.assertEqual("Result", observation.unsaved_evidences[0][0])
            self.assertIn("X25519", observation.unsaved_evidences[0][1])

            observation = observations[3]
            self.assertEqual("Elliptic curves deprecated by NIST", observation.title)
            self.assertEqual(
                "**Elliptic curves deprecated by NIST, disallowed after 2027:**\n* SECP256R1\n* X25519",
                observation.description,
            )
            self.assertEqual(Severity.SEVERITY_LOW, observation.parser_severity)
            self.assertEqual("https://www.example.org:443", observation.origin_endpoint_url)
            self.assertEqual("CryptoLyzer", observation.scanner)
            self.assertEqual(
                ["https://csrc.nist.gov/projects/crypto-transitions/timelines"],
                observation.unsaved_references,
            )
            self.assertEqual("Result", observation.unsaved_evidences[0][0])
            self.assertIn("SECP256R1", observation.unsaved_evidences[0][1])

            observation = observations[4]
            self.assertEqual("Unrecommended signature algorithms", observation.title)
            self.assertEqual(
                "**Unrecommended signature algorithms:**\n"
                "* RSA_SHA1\n* RSA_SHA224\n* RSA_SHA256\n* RSA_SHA384\n* RSA_SHA512",
                observation.description,
            )
            self.assertEqual(Severity.SEVERITY_MEDIUM, observation.parser_severity)
            self.assertEqual("https://www.example.org:443", observation.origin_endpoint_url)
            self.assertEqual("CryptoLyzer", observation.scanner)
            self.assertEqual(
                "https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/Publications/TechGuidelines/TG02102/BSI-TR-02102-2.pdf?__blob=publicationFile&v=5",
                observation.unsaved_references[0],
            )
            self.assertEqual(
                "https://docs.tlsref.org",
                observation.unsaved_references[1],
            )
            self.assertEqual("Result", observation.unsaved_evidences[0][0])
            self.assertIn("RSA_SHA224", observation.unsaved_evidences[0][1])

    def test_weak_tls(self):
        with open(path.dirname(__file__) + "/files/tls10.json") as testfile:
            parser, parser_instance, data = detect_parser(testfile)
            self.assertEqual("CryptoLyzer", parser.name)
            self.assertIsInstance(parser_instance, CryptoLyzerParser)

            observations, scanner = parser_instance.get_observations(data, Product(name="product"), None)

            self.assertEqual("CryptoLyzer", scanner)
            self.assertEqual(4, len(observations))

            observation = observations[0]
            self.assertEqual("Weak protocols detected", observation.title)
            self.assertEqual(
                "**Weak protocols:**\n* tls1\n* tls1_1",
                observation.description,
            )
            self.assertEqual(Severity.SEVERITY_HIGH, observation.parser_severity)
            self.assertEqual("https://tls-v1-0.badssl.com:443", observation.origin_endpoint_url)
            self.assertEqual("CryptoLyzer", observation.scanner)
            self.assertEqual(
                "https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/Publications/TechGuidelines/TG02102/BSI-TR-02102-2.pdf?__blob=publicationFile&v=5",
                observation.unsaved_references[0],
            )
            self.assertEqual(
                "https://docs.tlsref.org",
                observation.unsaved_references[1],
            )
            self.assertEqual("Result", observation.unsaved_evidences[0][0])
            self.assertIn("tls1_1", observation.unsaved_evidences[0][1])

            # the server doesn't support encrypt-then-MAC, therefore all cipher suites with CBC are reported
            observation = observations[1]
            self.assertEqual("Unrecommended TLS 1.2 cipher suites", observation.title)
            self.assertEqual(
                "**Unrecommended cipher suites:**\n"
                "* TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA256\n"
                "* TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA384\n"
                "* TLS_DHE_RSA_WITH_AES_128_CBC_SHA256\n"
                "* TLS_DHE_RSA_WITH_AES_256_CBC_SHA256\n"
                "* TLS_RSA_WITH_AES_128_GCM_SHA256\n"
                "* TLS_RSA_WITH_AES_256_GCM_SHA384\n"
                "* TLS_RSA_WITH_AES_128_CBC_SHA256\n"
                "* TLS_RSA_WITH_AES_256_CBC_SHA256\n\n"
                "Cipher suites with CBC are only recommended with encrypt-then-MAC, which the server does not support.",
                observation.description,
            )

            self.assertEqual("Elliptic curves deprecated by NIST", observations[2].title)
            self.assertEqual("Unrecommended signature algorithms", observations[3].title)
            self.assertEqual(
                "**Unrecommended signature algorithms:**\n"
                "* RSA_SHA1\n* RSA_SHA224\n* RSA_SHA256\n* RSA_SHA384\n* RSA_SHA512",
                observations[3].description,
            )

    def test_no_curves(self):
        data = self._load("no_observations.json")
        data["curves"] = None

        self.assertTrue(CryptoLyzerParser().check_format(data))
        self.assertEqual([], self._get_observations(data))

    def test_hybrid_curves(self):
        data = self._load("no_observations.json")
        data["curves"]["curves"] = [
            "X25519_ML_KEM_768",
            "SECP256R1_ML_KEM_768",
            "SECP384R1_ML_KEM_1024",
            "X25519_KYBER_768_R3",
        ]

        observations = self._get_observations(data)

        self.assertEqual(1, len(observations))
        self.assertEqual("**Unrecommended elliptic curves:**\n* X25519_KYBER_768_R3", observations[0].description)

    def test_hybrid_curves_not_deprecated_by_nist(self):
        data = self._load("no_observations.json")
        data["curves"]["curves"] = ["X25519_ML_KEM_768", "SECP256R1_ML_KEM_768", "SECP384R1"]

        self.assertEqual([], self._get_observations(data))

    def test_certificate_keys_deprecated_by_nist(self):
        data = self._load("no_observations.json")
        target = {"address": "www.example.org", "port": 443}
        ecdsa_256 = {"key_type": "ECDSA", "key_size": 256}
        ecdsa_384 = {"key_type": "ECDSA", "key_size": 384}

        for name, pubkeys in {
            "old format": [{"tls_certificate_chain": {"items": [ecdsa_256, ecdsa_384]}}],
            "new format": [
                {
                    "certificate_chain": {
                        "items": [{"algorithm": "ECDSA", "size": {"key_type": "ECDSA", "value": 256}}],
                    }
                }
            ],
            "reported once": [{"tls_certificate_chain": {"items": [ecdsa_256]}}] * 2,
        }.items():
            with self.subTest(name):
                data["pubkeys"] = {"target": target, "pubkeys": pubkeys}
                observations = self._get_observations(data)

                self.assertEqual(1, len(observations))
                self.assertEqual("Certificate keys deprecated by NIST", observations[0].title)
                self.assertEqual(
                    "**Certificate keys deprecated by NIST, disallowed after 2027:**\n* ECDSA 256 bits",
                    observations[0].description,
                )
                self.assertEqual(Severity.SEVERITY_LOW, observations[0].parser_severity)
                self.assertEqual("https://www.example.org:443", observations[0].origin_endpoint_url)
                self.assertEqual(
                    ["https://csrc.nist.gov/projects/crypto-transitions/timelines"],
                    observations[0].unsaved_references,
                )

        for name, pubkeys in {
            "no certificates": None,
            "empty chain": {"target": target, "pubkeys": [{"certificate_chain": {"items": []}}]},
            "ECDSA 256 only in the intermediate certificate": {
                "target": target,
                "pubkeys": [{"tls_certificate_chain": {"items": [ecdsa_384, ecdsa_256]}}],
            },
            "RSA": {
                "target": target,
                "pubkeys": [{"tls_certificate_chain": {"items": [{"key_type": "RSA", "key_size": 2048}]}}],
            },
        }.items():
            with self.subTest(name):
                data["pubkeys"] = pubkeys
                self.assertEqual([], self._get_observations(data))

    def test_dsa(self):
        data = self._load("no_observations.json")
        data["ciphers"][0]["cipher_suites"] = ["TLS_DHE_DSS_WITH_AES_128_GCM_SHA256"]
        data["sigalgos"]["sig_algos"] = ["DSA_SHA256"]

        observations = self._get_observations(data)

        self.assertEqual(2, len(observations))
        self.assertEqual(
            "**Unrecommended cipher suites:**\n* TLS_DHE_DSS_WITH_AES_128_GCM_SHA256", observations[0].description
        )
        self.assertEqual("**Unrecommended signature algorithms:**\n* DSA_SHA256", observations[1].description)

    def test_cbc_encrypt_then_mac(self):
        data = self._load("no_observations.json")

        for encrypt_then_mac_supported in (True, None):
            with self.subTest(encrypt_then_mac_supported=encrypt_then_mac_supported):
                data["extensions"]["encrypt_then_mac_supported"] = encrypt_then_mac_supported
                self.assertEqual([], self._get_observations(data))

        data["extensions"]["encrypt_then_mac_supported"] = False
        observations = self._get_observations(data)

        self.assertEqual(1, len(observations))
        self.assertEqual(
            "**Unrecommended cipher suites:**\n"
            "* TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA384\n"
            "* TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA256\n\n"
            "Cipher suites with CBC are only recommended with encrypt-then-MAC, which the server does not support.",
            observations[0].description,
        )

        # never recommended, therefore encrypt-then-MAC is not the reason
        data["ciphers"][0]["cipher_suites"] = ["TLS_RSA_WITH_AES_128_CBC_SHA256"]
        observations = self._get_observations(data)

        self.assertEqual(1, len(observations))
        self.assertEqual(
            "**Unrecommended cipher suites:**\n* TLS_RSA_WITH_AES_128_CBC_SHA256", observations[0].description
        )

    def test_dh_key_size(self):
        data = self._load("no_observations.json")
        target = {"address": "www.example.org", "port": 443}

        for dhparam in (None, {"key_size": 2048}, {"key_size": {"key_type": "DHE", "value": 2048}}):
            with self.subTest(dhparam=dhparam):
                data["dhparams"] = {"target": target, "groups": [], "dhparam": dhparam}
                self.assertEqual([], self._get_observations(data))

        for key_size in (1024, {"key_type": "DHE", "value": 1024}):
            with self.subTest(key_size=key_size):
                data["dhparams"] = {"target": target, "groups": [], "dhparam": {"key_size": key_size}}
                observations = self._get_observations(data)

                self.assertEqual(1, len(observations))
                self.assertEqual("Weak Diffie-Hellman key size", observations[0].title)
                self.assertEqual(
                    "**Diffie-Hellman key size:** 1024 bits, should be at least 2048 bits",
                    observations[0].description,
                )
                self.assertEqual(Severity.SEVERITY_MEDIUM, observations[0].parser_severity)
                self.assertEqual("https://www.example.org:443", observations[0].origin_endpoint_url)
                self.assertEqual("Result", observations[0].unsaved_evidences[0][0])
                self.assertIn("1024", observations[0].unsaved_evidences[0][1])
                self.assertEqual("https://docs.tlsref.org", observations[0].unsaved_references[1])

    def _load(self, filename: str) -> dict:
        with open(path.dirname(__file__) + "/files/" + filename) as testfile:
            return load(testfile)

    def _get_observations(self, data: dict) -> list[Observation]:
        return CryptoLyzerParser().get_observations(data, Product(name="product"), None)[0]
