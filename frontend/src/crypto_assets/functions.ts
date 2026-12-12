export const IDENTIFIER_CRYPTO_ASSET_LIST = "cryptoassetlist";
export const IDENTIFIER_CRYPTO_ASSET_EMBEDDED_LIST = "cryptoassetembeddedlist";

export function setListIdentifier(identifier: string): void {
    localStorage.removeItem(IDENTIFIER_CRYPTO_ASSET_LIST);
    localStorage.removeItem(IDENTIFIER_CRYPTO_ASSET_EMBEDDED_LIST);

    localStorage.setItem(identifier, "true");
}
