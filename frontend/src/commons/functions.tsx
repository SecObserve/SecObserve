import { PackageURL } from "packageurl-js";
import { RaRecord, SortPayload } from "ra-core";
import { useSyncExternalStore } from "react";
import { oneDark, oneLight } from "react-syntax-highlighter/dist/esm/styles/prism";

import { getResolvedSettingTheme, getSettingPackageInfoPreference } from "../access_control/users/functions";
import { httpClient } from "../commons/ra-data-django-rest-framework";
import {
    OBSERVATION_SEVERITY_CRITICAL,
    OBSERVATION_SEVERITY_HIGH,
    OBSERVATION_SEVERITY_LOW,
    OBSERVATION_SEVERITY_MEDIUM,
    OBSERVATION_SEVERITY_NONE,
    OBSERVATION_SEVERITY_UNKNOWN,
    OBSERVATION_STATUS_AFFECTED,
    OBSERVATION_STATUS_FALSE_POSITIVE,
    OBSERVATION_STATUS_NOT_AFFECTED,
    OBSERVATION_STATUS_NOT_SECURITY,
    OBSERVATION_STATUS_RISK_ACCEPTED,
} from "../core/types";
import {
    EVALUATION_RESULT_ALLOWED,
    EVALUATION_RESULT_FORBIDDEN,
    EVALUATION_RESULT_IGNORED,
    EVALUATION_RESULT_REVIEW_REQUIRED,
    EVALUATION_RESULT_UNKNOWN,
} from "../licenses/types";
import { DATE_FORMAT_BROWSER, DATE_FORMAT_DOTTED, DATE_FORMAT_ISO8601, DATE_FORMAT_UK, DATE_FORMAT_US } from "./types";

export function getErrorMessage(error: unknown) {
    if (error instanceof Error) return error.message;
    return String(error);
}

export function getIconAndFontColor() {
    if (getResolvedSettingTheme() == "dark") {
        return "white";
    } else {
        return "black";
    }
}

export function getUserOptionText(user: RaRecord): string {
    if (user.full_name && user.username !== user.full_name) {
        return `${user.full_name} (${user.username})`;
    }
    return user.full_name;
}

export function get_severity_color(severity: string): string {
    let backgroundColor = "transparent";
    switch (severity) {
        case OBSERVATION_SEVERITY_UNKNOWN:
            backgroundColor = "#00B4F0";
            break;
        case OBSERVATION_SEVERITY_NONE:
            backgroundColor = "#53aa33";
            break;
        case OBSERVATION_SEVERITY_LOW:
            backgroundColor = "#ffcb0d";
            break;
        case OBSERVATION_SEVERITY_MEDIUM:
            backgroundColor = "#f9a009";
            break;
        case OBSERVATION_SEVERITY_HIGH:
            backgroundColor = "#df3d03";
            break;
        case OBSERVATION_SEVERITY_CRITICAL:
            backgroundColor = "#cc0500";
            break;
    }
    return backgroundColor;
}

export function get_evaluation_result_color(record: any, evaluation_result: string | null): string {
    if (!evaluation_result) {
        if (record?.component_license_data) {
            evaluation_result = record.component_license_data.evaluation_result;
        } else {
            evaluation_result = record.evaluation_result;
        }
    }

    let backgroundColor = "transparent";
    switch (evaluation_result) {
        case EVALUATION_RESULT_ALLOWED:
            backgroundColor = "#53aa33";
            break;
        case EVALUATION_RESULT_FORBIDDEN:
            backgroundColor = "#df3d03";
            break;
        case EVALUATION_RESULT_REVIEW_REQUIRED:
            backgroundColor = "#f9a009";
            break;
        case EVALUATION_RESULT_UNKNOWN:
            backgroundColor = "#424242";
            break;
        case EVALUATION_RESULT_IGNORED:
            backgroundColor = "#424242";
            break;
    }
    return backgroundColor;
}

export function get_cwe_url(cwe: number): string {
    return "https://cwe.mitre.org/data/definitions/" + cwe + ".html";
}

export function get_cvss3_url(cvss_vector: string): string {
    if (cvss_vector.startsWith("CVSS:3.0/")) {
        return "https://www.first.org/cvss/calculator/3.0#" + cvss_vector;
    } else if (cvss_vector.startsWith("CVSS:3.1/")) {
        return "https://www.first.org/cvss/calculator/3.1#" + cvss_vector;
    }
    return "";
}

export function get_cvss4_url(cvss_vector: string): string {
    if (cvss_vector.startsWith("CVSS:4.0/")) {
        return "https://www.first.org/cvss/calculator/4.0#" + cvss_vector;
    }
    return "";
}

export function get_purl_url(component_purl: string): string | null {
    if (component_purl === "") {
        return null;
    }

    try {
        const purl = PackageURL.fromString(component_purl);

        if (purl.type === undefined || purl.name === undefined) {
            return null;
        }

        let package_info_preference = getSettingPackageInfoPreference();
        package_info_preference ??= "open/source/insights";

        let namespace_separator = "/";
        if (purl.type === "maven") {
            namespace_separator = ":";
        }

        let component_purl_url: string | null = null;

        if (package_info_preference === "open/source/insights") {
            component_purl_url = get_purl_url_deps_dev(
                purl.type,
                purl.namespace,
                purl.name,
                purl.version,
                namespace_separator
            );
        }

        component_purl_url ??= get_purl_url_ecosyste_ms(purl.type, purl.namespace, purl.name, namespace_separator);

        return component_purl_url;
    } catch (e: unknown) {
        console.warn("PURL " + component_purl + " is not valid: " + getErrorMessage(e));
        return null;
    }
}

function get_purl_url_deps_dev(
    purl_type: string,
    purl_namespace: string | undefined,
    purl_name: string,
    purl_version: string | undefined,
    namespace_separator: string
): string | null {
    let purl_url: string | null = null;

    const typeArray: string[] = ["cargo", "golang", "maven", "npm", "nuget", "pypi"];
    if (purl_type !== null && purl_name !== null && typeArray.includes(purl_type)) {
        let deps_dev_type = purl_type;
        if (purl_type === "golang") {
            deps_dev_type = "go";
        }

        purl_url = "https://deps.dev/" + deps_dev_type + "/";
        if (purl_namespace !== undefined) {
            purl_url += encodeURIComponent(purl_namespace) + encodeURIComponent(namespace_separator);
        }
        purl_url += encodeURIComponent(purl_name);
        if (purl_version !== undefined) {
            purl_url += "/" + purl_version;
        }
    }

    return purl_url;
}

function get_purl_url_ecosyste_ms(
    purl_type: string,
    purl_namespace: string | undefined,
    purl_name: string,
    namespace_separator: string
): string | null {
    let purl_url: string | null = null;

    const types: Record<string, string> = {
        npm: "npmjs.org",
        golang: "proxy.golang.org",
        nuget: "nuget.org",
        maven: "repo1.maven.org",
        pypi: "pypi.org",
        composer: "packagist.org",
        gem: "rubygems.org",
        cargo: "crates.io",
        cocoapods: "cocoapods.org",
        cpan: "cpan.org",
        cran: "cran.r-project.org",
        hackage: "hackage.haskell.org",
    };

    if (Object.keys(types).includes(purl_type)) {
        const ecosystems_type = types[purl_type]; // eslint-disable-line security/detect-object-injection

        purl_url = "https://packages.ecosyste.ms/registries/" + ecosystems_type + "/packages/";
        if (purl_namespace !== undefined) {
            purl_url += encodeURIComponent(purl_namespace) + encodeURIComponent(namespace_separator);
        }
        purl_url += encodeURIComponent(purl_name);
    }

    return purl_url;
}

const rtf = new Intl.RelativeTimeFormat("en", {
    localeMatcher: "best fit",
    numeric: "auto", // change to "always" if you want 1 day ago/from now
    // instead of yesterday/tomorrow
    style: "long",
});

export const humanReadableDate = (date: string | undefined) => {
    if (date === undefined) {
        return "";
    }

    const today = new Date().setHours(23, 59, 59, 999);
    const diffInMs = Date.parse(date).valueOf() - today.valueOf();
    const diffInDays = diffInMs / (1000 * 60 * 60 * 24);
    return rtf.format(Math.trunc(diffInDays), "day").replace(" ago", "");
};

const settings_subscribers = new Set<() => void>();

function set_in_local_storage(key: string, path: string): Promise<void> {
    return httpClient(window.__RUNTIME_CONFIG__.API_BASE_URL + path).then((response) => {
        const value = JSON.stringify(response.json);
        if (value !== localStorage.getItem(key)) {
            localStorage.setItem(key, value);
            settings_subscribers.forEach((subscriber) => subscriber());
        }
    });
}

export const set_settings_in_local_storage = () => set_in_local_storage("settings", "/status/settings/");

// Picks up instance permissions a superuser has changed since the user signed in
export const set_user_in_local_storage = () => set_in_local_storage("user", "/users/me/");

function subscribe_to_settings(subscriber: () => void): () => void {
    settings_subscribers.add(subscriber);
    // The storage event is only fired for changes made by other browser tabs
    window.addEventListener("storage", subscriber);
    return () => {
        settings_subscribers.delete(subscriber);
        window.removeEventListener("storage", subscriber);
    };
}

/** Re-renders a component that stays mounted when the settings or the user change, other components read them when mounting. */
export function useSettingsSnapshot(): string {
    return useSyncExternalStore(
        subscribe_to_settings,
        () => `${localStorage.getItem("settings")}${localStorage.getItem("user")}`
    );
}

export const feature_disable_user_login = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        return features.indexOf("feature_disable_user_login") !== -1;
    } catch {
        return false;
    }
};

export const feature_email = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_vex_position = features.indexOf("feature_email");
        return feature_vex_position !== -1;
    } catch {
        return false;
    }
};

export const feature_vex_enabled = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_vex_position = features.indexOf("feature_vex");
        return feature_vex_position !== -1;
    } catch {
        return false;
    }
};

export function settings_risk_acceptance_expiry_date(): string | null {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const risk_acceptance_expiry_days = settings.risk_acceptance_expiry_days ?? null;
        if (risk_acceptance_expiry_days === null) {
            return null;
        }
        const date = new Date();
        date.setDate(date.getDate() + risk_acceptance_expiry_days);
        return date.toISOString().split("T")[0];
    } catch {
        return null;
    }
}

export function settings_background_tasks_time_zone(): string {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        return settings.background_tasks_time_zone ?? "UTC";
    } catch {
        return "UTC";
    }
}

export function settings_vex_justification_style(): string | null {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const vex_justification_style = settings.vex_justification_style ?? null;
        if (vex_justification_style === null) {
            return null;
        }
        return vex_justification_style;
    } catch {
        return null;
    }
}

// DateField calls this for every row and column of a list, so cache the parsed value per raw settings
let settings_date_format_cache: { raw: string | null; value: string } | null = null;

export function settings_date_format(): string {
    const raw = localStorage.getItem("settings");
    if (settings_date_format_cache?.raw === raw) {
        return settings_date_format_cache.value;
    }

    let value: string;
    try {
        const settings = JSON.parse(raw ?? "{}");
        value = settings.date_format ?? DATE_FORMAT_BROWSER;
    } catch {
        value = DATE_FORMAT_BROWSER;
    }

    settings_date_format_cache = { raw: raw, value: value };
    return value;
}

/** The locales that Intl uses to render dates and times in the configured date format. */
export function date_format_locales(date_format: string): string | undefined {
    switch (date_format) {
        case DATE_FORMAT_ISO8601:
            // sv-SE renders dates and times as 2024-12-31 23:59:59
            return "sv-SE";
        case DATE_FORMAT_US:
            return "en-US";
        case DATE_FORMAT_UK:
            return "en-GB";
        case DATE_FORMAT_DOTTED:
            return "de-DE";
        default:
            return undefined;
    }
}

/** Format a date and time in the configured date format, for values that are not rendered with a DateField. */
export function format_date_time(value: string | number | Date): string {
    const date = value instanceof Date ? value : new Date(value);
    return date.toLocaleString(date_format_locales(settings_date_format()));
}

/** Format a date in the configured date format, for values that are not rendered with a DateField. */
export function format_date(value: string | number | Date): string {
    const date = value instanceof Date ? value : new Date(value);
    return date.toLocaleDateString(date_format_locales(settings_date_format()));
}

/** Format a time in the configured date format, for values that are not rendered with a DateField. */
export function format_time(value: string | number | Date): string {
    const date = value instanceof Date ? value : new Date(value);
    return date.toLocaleTimeString(date_format_locales(settings_date_format()), { hour: "2-digit", minute: "2-digit" });
}

export const feature_general_rules_need_approval_enabled = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_general_rules_need_approval = features.indexOf("feature_general_rules_need_approval");
        return feature_general_rules_need_approval !== -1;
    } catch {
        return false;
    }
};

export const feature_license_management = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_vex_position = features.indexOf("feature_license_management");
        return feature_vex_position !== -1;
    } catch {
        return false;
    }
};

export const feature_automatic_api_import = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_vex_position = features.indexOf("feature_automatic_api_import");
        return feature_vex_position !== -1;
    } catch {
        return false;
    }
};

export const feature_automatic_osv_scanning = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_automatic_osv_scanning = features.indexOf("feature_automatic_osv_scanning");
        return feature_automatic_osv_scanning !== -1;
    } catch {
        return false;
    }
};

export const feature_automatic_vulnerablecode_scanning = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_automatic_vulnerablecode_scanning = features.indexOf("feature_automatic_vulnerablecode_scanning");
        return feature_automatic_vulnerablecode_scanning !== -1;
    } catch {
        return false;
    }
};

export const vulnerablecode_base_url_is_set = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const vulnerablecode_base_url_is_set = features.indexOf("vulnerablecode_base_url_is_set");
        return vulnerablecode_base_url_is_set !== -1;
    } catch {
        return false;
    }
};

export const feature_scancodeio_integration = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_scancodeio_integration = features.indexOf("feature_scancodeio_integration");
        return feature_scancodeio_integration !== -1;
    } catch {
        return false;
    }
};

export const feature_exploit_information = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_vex_position = features.indexOf("feature_exploit_information");
        return feature_vex_position !== -1;
    } catch {
        return false;
    }
};

export const feature_show_product_header_chips = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_show_product_header_chips = features.indexOf("feature_show_product_header_chips");
        return feature_show_product_header_chips !== -1;
    } catch {
        return false;
    }
};

export const feature_email_invitations = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_email_invitations = features.indexOf("feature_email_invitations");
        return feature_email_invitations !== -1;
    } catch {
        return false;
    }
};

export const feature_audit_trail = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        return features.indexOf("feature_audit_trail") !== -1;
    } catch {
        return false;
    }
};

export const feature_uploaded_file_archive = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        return features.indexOf("feature_uploaded_file_archive") !== -1;
    } catch {
        return false;
    }
};

export const feature_crypto_assets = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        return features.indexOf("feature_crypto_assets") !== -1;
    } catch {
        return false;
    }
};

export const feature_full_text_search = () => {
    try {
        const settings = JSON.parse(localStorage.getItem("settings") ?? "{}");
        const features = settings.features ?? [];
        const feature_full_text_search = features.indexOf("feature_full_text_search");
        return feature_full_text_search !== -1;
    } catch {
        return false;
    }
};

export const justificationIsEnabledForStatus = (status: string) => {
    const vex_enabled = feature_vex_enabled();
    const justification_recommended_for_status = [
        OBSERVATION_STATUS_NOT_AFFECTED,
        OBSERVATION_STATUS_NOT_SECURITY,
        OBSERVATION_STATUS_FALSE_POSITIVE,
    ].includes(status);
    return vex_enabled && justification_recommended_for_status;
};

export const remediationsAreEnabledForStatus = (status: string) => {
    const vex_enabled = feature_vex_enabled();
    const remediations_recommended_for_status = [
        OBSERVATION_STATUS_RISK_ACCEPTED,
        OBSERVATION_STATUS_AFFECTED,
    ].includes(status);
    return vex_enabled && remediations_recommended_for_status;
};

export const is_superuser = () => {
    const user = localStorage.getItem("user");
    return user && JSON.parse(user).is_superuser;
};

// Superusers get all instance permissions from the backend
export const has_instance_permission = (permission: number) => {
    const user = localStorage.getItem("user");
    return !!user && !!JSON.parse(user).permissions?.includes(permission);
};

export const is_external = () => {
    const user = localStorage.getItem("user");
    return user && JSON.parse(user).is_external;
};

export const is_oidc_user = () => {
    const user = localStorage.getItem("user");
    return user && JSON.parse(user).is_oidc_user;
};

export function has_attribute(attribute: string, data: any, sort: SortPayload | undefined) {
    if (sort?.field === attribute) {
        return true;
    }

    if (!data || !Array.isArray(data)) {
        return false;
    }

    return data.some((entry: any) => {
        if (!entry) return false;

        // Handle nested attributes (e.g., "product_data.name")
        if (attribute.includes(".")) {
            const parts = attribute.split(".");
            let value: any = entry;
            for (const part of parts) {
                if (value && typeof value === "object") {
                    value = value[part]; // eslint-disable-line security/detect-object-injection
                } else {
                    value = undefined;
                    break;
                }
            }
            return value !== null && value !== undefined && value !== "";
        } else {
            const value = entry[attribute]; // eslint-disable-line security/detect-object-injection
            return value !== null && value !== undefined && value !== "";
        }
    });
}

export function getPrismTheme() {
    const theme = getResolvedSettingTheme();
    if (theme === "dark") {
        return oneDark;
    } else {
        return oneLight;
    }
}
