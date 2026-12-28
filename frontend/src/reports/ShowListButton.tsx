import ListIcon from "@mui/icons-material/List";
import { Button } from "@mui/material";
import queryString from "query-string";
import { MouseEvent } from "react";
import { useRecordContext, useStoreContext } from "react-admin";
import { useNavigate } from "react-router-dom";

import { getSettingRowsPerPage } from "../access_control/users/functions";
import { restoreDateFilters } from "../commons/custom_fields/DateRangeFilter";
import { resetProductGroupLists, resetProductLists } from "../core/observations/functions";
import { REPORT_ENTITY_CRYPTO_ASSETS, REPORT_ENTITY_LICENSE_COMPONENTS, REPORT_ENTITY_OBSERVATIONS } from "./functions";

// Lists that are not synchronized with the location take their parameters only from the store
type Target = { path: string; storeKey?: string };

const getTarget = (entity: string, filter: Record<string, any>): Target | null => {
    const { product, product_group } = filter;
    // Only the main lists have these filters, a product tab would apply them invisibly
    const fromMainList = !product || product_group || filter.branch_name || filter.origin_service_name;

    switch (entity) {
        case REPORT_ENTITY_OBSERVATIONS:
            if (product_group) {
                return {
                    path: `/product_groups/${product_group}/show/observations`,
                    storeKey: "observations.embedded.group",
                };
            }
            return { path: fromMainList ? "/observations" : `/products/${product}/show` };
        case REPORT_ENTITY_LICENSE_COMPONENTS:
            // There is no main list of license components
            return product
                ? { path: `/products/${product}/show/licenses`, storeKey: "license_components.embedded" }
                : null;
        case REPORT_ENTITY_CRYPTO_ASSETS:
            return fromMainList
                ? { path: "/crypto_assets" }
                : { path: `/products/${product}/show/crypto_assets`, storeKey: "crypto_assets.embedded" };
        default:
            return null;
    }
};

const ShowListButton = () => {
    const report = useRecordContext();
    const navigate = useNavigate();
    const store = useStoreContext();

    if (!report) {
        return null;
    }

    // No parseNumbers, it would change a version 1.10 to 1.1
    const { ordering, ...params } = queryString.parse(report.query ?? "", { parseBooleans: true });
    const target = getTarget(report.entity, params);
    if (!target) {
        return null;
    }

    const showList = (event: MouseEvent) => {
        // The button is in a clickable row of the list
        event.stopPropagation();

        const { current_severity, current_status, ...others } = restoreDateFilters(params);
        const filter: Record<string, any> = {
            ...others,
            // The inputs need an array, but a single value is parsed as a string
            ...(current_severity && { current_severity: [current_severity].flat() }),
            ...(current_status && { current_status: [current_status].flat() }),
        };
        const sort =
            typeof ordering === "string"
                ? { sort: ordering.replace(/^-/, ""), order: ordering.startsWith("-") ? "DESC" : "ASC" }
                : {};

        if (!target.storeKey) {
            if (target.path.startsWith("/products/")) {
                delete filter.product;
            }
            const search = { filter: JSON.stringify(filter), displayedFilters: "{}", ...sort };
            navigate(target.path + "?" + queryString.stringify(search));
            return;
        }

        // The tab sets the product or the product group itself.
        // The reset has to be done before storing the filters, otherwise it would remove them when the tab is opened.
        if (params.product_group) {
            delete filter.product_group;
            resetProductGroupLists(String(params.product_group));
        } else {
            delete filter.product;
            resetProductLists(String(params.product));
        }
        store.setItem(target.storeKey, {
            filter,
            displayedFilters: {},
            page: 1,
            perPage: getSettingRowsPerPage(),
            ...sort,
        });
        if (report.entity === REPORT_ENTITY_LICENSE_COMPONENTS) {
            // The overview doesn't have all filters
            localStorage.setItem("license_view", "detail");
        }
        navigate(target.path);
    };

    return (
        <Button size="small" startIcon={<ListIcon />} onClick={showList}>
            Show list
        </Button>
    );
};

export default ShowListButton;
