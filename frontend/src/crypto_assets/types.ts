export const CRYPTO_ASSET_TYPE_CHOICES = [
    { id: "algorithm", name: "Algorithm" },
    { id: "certificate", name: "Certificate" },
    { id: "protocol", name: "Protocol" },
    { id: "related-crypto-material", name: "Related crypto material" },
];

export const CRYPTO_COMPONENT_RELATION_PROVIDES = "provides";
export const CRYPTO_COMPONENT_RELATION_USES = "uses";

export const CRYPTO_MATERIAL_TYPE_CHOICES = [
    { id: "private-key", name: "Private key" },
    { id: "public-key", name: "Public key" },
    { id: "secret-key", name: "Secret key" },
    { id: "key", name: "Key" },
    { id: "ciphertext", name: "Ciphertext" },
    { id: "signature", name: "Signature" },
    { id: "digest", name: "Digest" },
    { id: "initialization-vector", name: "Initialization vector" },
    { id: "nonce", name: "Nonce" },
    { id: "seed", name: "Seed" },
    { id: "salt", name: "Salt" },
    { id: "shared-secret", name: "Shared secret" },
    { id: "tag", name: "Tag" },
    { id: "additional-data", name: "Additional data" },
    { id: "password", name: "Password" },
    { id: "credential", name: "Credential" },
    { id: "token", name: "Token" },
    { id: "other", name: "Other" },
    { id: "unknown", name: "Unknown" },
];

export const CRYPTO_PRIMITIVE_CHOICES = [
    { id: "drbg", name: "Deterministic random bit generator" },
    { id: "mac", name: "Message authentication code" },
    { id: "block-cipher", name: "Block cipher" },
    { id: "stream-cipher", name: "Stream cipher" },
    { id: "signature", name: "Signature" },
    { id: "hash", name: "Hash" },
    { id: "pke", name: "Public key encryption" },
    { id: "xof", name: "Extendable output function" },
    { id: "kdf", name: "Key derivation function" },
    { id: "key-agree", name: "Key agreement" },
    { id: "kem", name: "Key encapsulation mechanism" },
    { id: "ae", name: "Authenticated encryption" },
    { id: "combiner", name: "Combiner" },
    { id: "key-wrap", name: "Key wrap" },
    { id: "other", name: "Other" },
    { id: "unknown", name: "Unknown" },
];

// NIST post-quantum security categories, 0 means none of them is met
export const NIST_QUANTUM_SECURITY_LEVEL_CHOICES = [
    { id: 0, name: "0 (not quantum-safe)" },
    { id: 1, name: "1" },
    { id: 2, name: "2" },
    { id: 3, name: "3" },
    { id: 4, name: "4" },
    { id: 5, name: "5" },
    { id: 6, name: "6" },
];
