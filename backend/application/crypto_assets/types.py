class Crypto_Asset_Type:
    TYPE_ALGORITHM = "algorithm"
    TYPE_CERTIFICATE = "certificate"
    TYPE_PROTOCOL = "protocol"
    TYPE_RELATED_CRYPTO_MATERIAL = "related-crypto-material"

    TYPE_CHOICES = [
        (TYPE_ALGORITHM, "Algorithm"),
        (TYPE_CERTIFICATE, "Certificate"),
        (TYPE_PROTOCOL, "Protocol"),
        (TYPE_RELATED_CRYPTO_MATERIAL, "Related crypto material"),
    ]


class Crypto_Material_Type:
    TYPE_CHOICES = [
        ("private-key", "Private key"),
        ("public-key", "Public key"),
        ("secret-key", "Secret key"),
        ("key", "Key"),
        ("ciphertext", "Ciphertext"),
        ("signature", "Signature"),
        ("digest", "Digest"),
        ("initialization-vector", "Initialization vector"),
        ("nonce", "Nonce"),
        ("seed", "Seed"),
        ("salt", "Salt"),
        ("shared-secret", "Shared secret"),
        ("tag", "Tag"),
        ("additional-data", "Additional data"),
        ("password", "Password"),
        ("credential", "Credential"),
        ("token", "Token"),
        ("other", "Other"),
        ("unknown", "Unknown"),
    ]


class Crypto_Primitive:
    TYPE_CHOICES = [
        ("drbg", "Deterministic random bit generator"),
        ("mac", "Message authentication code"),
        ("block-cipher", "Block cipher"),
        ("stream-cipher", "Stream cipher"),
        ("signature", "Signature"),
        ("hash", "Hash"),
        ("pke", "Public key encryption"),
        ("xof", "Extendable output function"),
        ("kdf", "Key derivation function"),
        ("key-agree", "Key agreement"),
        ("kem", "Key encapsulation mechanism"),
        ("ae", "Authenticated encryption"),
        ("combiner", "Combiner"),
        ("key-wrap", "Key wrap"),
        ("other", "Other"),
        ("unknown", "Unknown"),
    ]


class Crypto_Component_Relation_Type:
    TYPE_PROVIDES = "provides"
    TYPE_USES = "uses"

    TYPE_CHOICES = [
        (TYPE_PROVIDES, "Provides"),
        (TYPE_USES, "Uses"),
    ]
