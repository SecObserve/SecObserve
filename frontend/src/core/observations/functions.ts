import { Identifier } from "react-admin";

export const IDENTIFIER_OBSERVATION_LIST = "observationlist";
export const IDENTIFIER_OBSERVATION_EMBEDDED_LIST = "observationembeddedlist";
export const IDENTIFIER_OBSERVATION_GROUP_EMBEDDED_LIST = "observationgroupembeddedlist";
export const IDENTIFIER_OBSERVATION_DASHBOARD_LIST = "observationdashboardlist";
export const IDENTIFIER_OBSERVATION_REVIEW_LIST = "observationreviewlist";
export const IDENTIFIER_OBSERVATION_REVIEW_LIST_PRODUCT = "observationreviewlistproduct";
export const IDENTIFIER_OBSERVATION_COMPONENT_LIST = "observationcomponentlist";

export const STORE_KEY_PRODUCT = "observations.embedded";
export const STORE_KEY_PRODUCT_GROUP = "observations.embedded.group";

export function setListIdentifier(identifier: string): void {
    localStorage.removeItem(IDENTIFIER_OBSERVATION_LIST);
    localStorage.removeItem(IDENTIFIER_OBSERVATION_EMBEDDED_LIST);
    localStorage.removeItem(IDENTIFIER_OBSERVATION_GROUP_EMBEDDED_LIST);
    localStorage.removeItem(IDENTIFIER_OBSERVATION_DASHBOARD_LIST);
    localStorage.removeItem(IDENTIFIER_OBSERVATION_REVIEW_LIST);
    localStorage.removeItem(IDENTIFIER_OBSERVATION_REVIEW_LIST_PRODUCT);
    localStorage.removeItem(IDENTIFIER_OBSERVATION_COMPONENT_LIST);

    localStorage.setItem(identifier, "true");
}

function resetStoredLists(localStorageKey: string, id: Identifier, storeKeys: string[]): void {
    const current_id = localStorage.getItem(localStorageKey);
    if (current_id == null || Number(current_id) !== Number(id)) {
        storeKeys.forEach((storeKey) => localStorage.removeItem("RaStore." + storeKey));
        localStorage.setItem(localStorageKey, String(id));
    }
}

// The stored list params of the previous product or product group have to be removed when it changes
export function resetProductLists(product_id: Identifier): void {
    resetStoredLists("observationembeddedlist.product", product_id, [
        STORE_KEY_PRODUCT,
        "license_components.embedded",
        "license_components.overview",
        "vulnerability_checks.embedded",
        "crypto_assets.embedded",
    ]);
}

export function resetProductGroupLists(product_group_id: Identifier): void {
    resetStoredLists("observationgroupembeddedlist.product_group", product_group_id, [STORE_KEY_PRODUCT_GROUP]);
}
