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
