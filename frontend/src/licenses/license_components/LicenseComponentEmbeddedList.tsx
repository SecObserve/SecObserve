import { Stack } from "@mui/material";
import queryString from "query-string";
import { Fragment, useEffect, useState } from "react";
import {
    Datagrid,
    FilterForm,
    FunctionField,
    ListContextProvider,
    ReferenceInput,
    ResourceContextProvider,
    SelectField,
    TextField,
    TextInput,
    WithListContext,
    useListController,
    useRecordContext,
} from "react-admin";

import { PERMISSION_COMPONENT_LICENSE_DELETE } from "../../access_control/types";
import { getSettingListSize, getSettingRowsPerPage } from "../../access_control/users/functions";
import { BranchReferenceInput } from "../../commons/custom_fields/BranchReferenceInput";
import { CustomPagination } from "../../commons/custom_fields/CustomPagination";
import { resolveDateFilters } from "../../commons/custom_fields/DateRangeFilter";
import { EvaluationResultField } from "../../commons/custom_fields/EvaluationResultField";
import { ServiceReferenceInput } from "../../commons/custom_fields/ServiceReferenceInput";
import { has_attribute } from "../../commons/functions";
import { AutocompleteInputMedium } from "../../commons/layout/themes";
import { getOrderingQuery } from "../../commons/ra-data-django-rest-framework";
import { usePublishBranchFilter } from "../../core/products/BranchFilterContext";
import { PURL_TYPE_CHOICES } from "../../core/types";
import SaveAsReportButton from "../../reports/SaveAsReportButton";
import { REPORT_ENTITY_LICENSE_COMPONENTS } from "../../reports/functions";
import { COMPONENT_TYPE_CHOICES, EVALUATION_RESULT_CHOICES } from "../types";
import LicenseComponentBulkDeleteButton from "./LicenseComponentBulkDeleteButton";
import { IDENTIFIER_LICENSE_COMPONENT_EMBEDDED_LIST, setListIdentifier } from "./functions";

type LicenseComponentEmbeddedListProps = {
    product: any;
    expand?: boolean;
    component_purl_type?: string;
    origin_service?: number;
};

const BulkActionButtons = (product: any) => (
    <Fragment>
        {product.product?.permissions?.includes(PERMISSION_COMPONENT_LICENSE_DELETE) && (
            <LicenseComponentBulkDeleteButton product={product.product} />
        )}
    </Fragment>
);

const licenseNameStyle = (type: string): string => {
    if (type === "" || type === "Non-SPDX" || type === "Multiple") {
        return "italic";
    }
    return "normal";
};

const LicenseComponentEmbeddedList = ({
    product,
    expand,
    component_purl_type,
    origin_service,
}: LicenseComponentEmbeddedListProps) => {
    setListIdentifier(IDENTIFIER_LICENSE_COMPONENT_EMBEDDED_LIST);

    const [initialExpand, setInitialExpand] = useState(true);

    const showLicenseComponent = (id: any) => {
        return "../../../../license_components/" + id + "/show";
    };

    function listFilters() {
        const filters = [];
        if (product?.has_branches) {
            filters.push(
                <BranchReferenceInput source="branch" product={product.id} for_license_components={true} alwaysOn />
            );
        }
        filters.push(
            <TextInput source="effective_license_name" label="License" alwaysOn />,
            <AutocompleteInputMedium
                source="evaluation_result"
                label="Evaluation result"
                choices={EVALUATION_RESULT_CHOICES}
                alwaysOn
            />,
            <TextInput source="component_name" label="Component" alwaysOn />,
            <TextInput source="component_version" label="Version" alwaysOn />,
            <ReferenceInput
                source="component_purl_type"
                reference="purl_types"
                filter={{ product: product.id, for_license_components: true }}
                alwaysOn
            >
                <AutocompleteInputMedium optionText="name" label="Ecosystem" />
            </ReferenceInput>,
            <AutocompleteInputMedium source="component_type" label="Type" choices={COMPONENT_TYPE_CHOICES} alwaysOn />
        );
        if (product?.has_services) {
            filters.push(<ServiceReferenceInput source="origin_service" product={product.id} alwaysOn />);
        }
        if (product?.has_concluded_comments) {
            filters.push(<TextInput source="manual_concluded_comment" alwaysOn />);
        }
        return filters;
    }

    let filter: any = { product: Number(product.id) };
    let filterDefaultValues: any = {};

    const record = useRecordContext();
    if (expand) {
        if (initialExpand) {
            localStorage.removeItem("RaStore.license_components.embedded");
            setInitialExpand(false);
        }
        if (record?.branch_name) {
            filter = { ...filter, branch_name_exact: record.branch_name };
        }
        if (record?.effective_license_name) {
            filter = { ...filter, effective_license_name_exact: record.effective_license_name };
        }
        if (record?.evaluation_result) {
            filter = { ...filter, evaluation_result: record.evaluation_result };
        }
        if (component_purl_type) {
            filter = { ...filter, component_purl_type: component_purl_type };
        }
        if (origin_service) {
            filter = { ...filter, origin_service: origin_service };
        }
        if (record) {
            const storedFilters = {
                branch_name: record.branch_name,
                effective_license_name: record.effective_license_name,
                evaluation_result: record.evaluation_result,
                component_purl_type: component_purl_type,
                origin_service: origin_service,
            };
            localStorage.setItem("license_component_expand_filters", JSON.stringify({ storedFilters }));
        }
    } else {
        filterDefaultValues = { branch: product.repository_default_branch };
        localStorage.removeItem("license_component_expand_filters");
    }

    const listContext = useListController({
        filter: filter,
        perPage: getSettingRowsPerPage(),
        resource: "license_components",
        sort: { field: "evaluation_result", order: "ASC" },
        filterDefaultValues: filterDefaultValues,
        disableSyncWithLocation: true,
        storeKey: "license_components.embedded",
    });

    // The list of an expanded row has no branch filter of its own, it shares the one of the list above it
    usePublishBranchFilter("licenses", listContext.filterValues?.branch, !expand);

    useEffect(() => {
        const storage = localStorage.getItem("RaStore.license_components.embedded");
        if (storage) {
            localStorage.setItem("RaStore.license_components.overview", storage);
        }
    }, [listContext.filterValues, listContext.sort]);

    if (listContext.isLoading) {
        return <div>Loading...</div>;
    }

    return (
        <ResourceContextProvider value="license_components">
            <ListContextProvider value={listContext}>
                <div style={{ width: "100%" }}>
                    {!expand && (
                        <Stack direction="row" sx={{ justifyContent: "space-between" }}>
                            <FilterForm filters={listFilters()} />
                            <SaveAsReportButton
                                entity={REPORT_ENTITY_LICENSE_COMPONENTS}
                                query={() =>
                                    queryString.stringify({
                                        ...filter,
                                        ...resolveDateFilters(listContext.filterValues ?? {}, true),
                                        ...getOrderingQuery({ sort: listContext.sort }),
                                    })
                                }
                            />
                        </Stack>
                    )}
                    <WithListContext
                        render={({ data, sort }) => (
                            <Datagrid
                                size={getSettingListSize()}
                                rowClick={showLicenseComponent}
                                bulkActionButtons={
                                    product?.permissions?.includes(PERMISSION_COMPONENT_LICENSE_DELETE) && (
                                        <BulkActionButtons product={product} />
                                    )
                                }
                                resource="license_components"
                            >
                                {!expand && product?.has_branches && (
                                    <TextField source="branch_name" label="Branch / Version" />
                                )}
                                <FunctionField
                                    label="License"
                                    sortBy="effective_license_name"
                                    render={(record: any) => (
                                        <span style={{ fontStyle: licenseNameStyle(record.effective_license_type) }}>
                                            {record.effective_license_name}
                                        </span>
                                    )}
                                />
                                {!expand && (
                                    <EvaluationResultField
                                        source="evaluation_result"
                                        label="Evaluation result"
                                        sortable={true}
                                    />
                                )}
                                <TextField source="component_name" label="Component" sortBy="component_name_version" />
                                <TextField source="component_version" label="Version" sortable={false} />
                                {has_attribute("component_purl_type", data, sort) && (
                                    <SelectField
                                        source="component_purl_type"
                                        label="Ecosystem"
                                        choices={PURL_TYPE_CHOICES}
                                    />
                                )}
                                {has_attribute("component_type", data, sort) && (
                                    <TextField source="component_type" label="Type" />
                                )}
                                {has_attribute("origin_service_name", data, sort) && (
                                    <TextField source="origin_service_name" label="Service" />
                                )}
                                {product?.has_concluded_comments && <TextField source="manual_concluded_comment" />}
                            </Datagrid>
                        )}
                    />
                    <WithListContext
                        render={({ total }) => (
                            <Fragment>{((expand && total && total > 25) || !expand) && <CustomPagination />}</Fragment>
                        )}
                    />
                </div>
            </ListContextProvider>
        </ResourceContextProvider>
    );
};

export default LicenseComponentEmbeddedList;
