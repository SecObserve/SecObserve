import { ReactElement } from "react";
import {
    BooleanField,
    ChipField,
    Datagrid,
    FunctionField,
    ListBase,
    ListView,
    NumberField,
    TextField,
    WithListContext,
} from "react-admin";

import observations from ".";
import {
    getSettingListSize,
    getSettingRowsPerPage,
    useObservationColumnVisibility,
} from "../../access_control/users/functions";
import { CustomPagination } from "../../commons/custom_fields/CustomPagination";
import ListExportMenu from "../../commons/custom_fields/ListExportMenu";
import { SeverityField } from "../../commons/custom_fields/SeverityField";
import { has_attribute, humanReadableDate } from "../../commons/functions";
import ListHeader from "../../commons/layout/ListHeader";
import { OBSERVATION_STATUS_ACTIVE, Observation, Product } from "../types";
import ObservationBulkAssessment from "./ObservationBulkAssessment";
import ObservationExpand from "./ObservationExpand";
import { ObservationFilterBar } from "./ObservationFilterBar";
import { IDENTIFIER_OBSERVATION_LIST, setListIdentifier } from "./functions";

const BulkActionButtons = () => <ObservationBulkAssessment product={null} storeKey="observations.list" />;

type ObservationDatagridProps = {
    bulkActionButtons: ReactElement | false;
    // With a product, the columns for product and product group are hidden and the branch is the first column
    product?: Product;
    hideProductGroup?: boolean;
    // All observations of a component have the same component
    hideComponent?: boolean;
};

export const ObservationDatagrid = ({
    bulkActionButtons,
    product,
    hideProductGroup,
    hideComponent,
}: ObservationDatagridProps) => {
    const isColumnVisible = useObservationColumnVisibility();

    return (
        <WithListContext
            render={({ data, sort }) => (
                <Datagrid
                    size={getSettingListSize()}
                    sx={{ width: "100%" }}
                    rowClick="show"
                    bulkActionButtons={bulkActionButtons}
                    expand={<ObservationExpand showComponent={!hideComponent} />}
                    expandSingle
                >
                    {product && has_attribute("branch_name", data, sort) && (
                        <TextField source="branch_name" label="Branch / Version" />
                    )}
                    <TextField source="title" />
                    <SeverityField label="Severity" source="current_severity" />
                    <ChipField source="current_status" label="Status" />
                    {has_attribute("current_priority", data, sort) && (
                        <ChipField source="current_priority" label="Priority" />
                    )}
                    {has_attribute("epss_score", data, sort) && <NumberField source="epss_score" label="EPSS" />}
                    {!product && <TextField source="product_data.name" label="Product" />}
                    {!product && !hideProductGroup && has_attribute("product_data.product_group_name", data, sort) && (
                        <TextField source="product_data.product_group_name" label="Group" />
                    )}
                    {!product && has_attribute("branch_name", data, sort) && (
                        <TextField source="branch_name" label="Branch / Version" />
                    )}
                    {has_attribute("origin_service_name", data, sort) && (
                        <TextField source="origin_service_name" label="Service" />
                    )}
                    {!hideComponent && has_attribute("origin_component_name_version", data, sort) && (
                        <TextField
                            source="origin_component_name_version"
                            label="Component"
                            sx={{ wordBreak: "break-word" }}
                        />
                    )}
                    {has_attribute("origin_docker_image_name_tag_short", data, sort) && (
                        <TextField
                            source="origin_docker_image_name_tag_short"
                            label="Container"
                            sx={{ wordBreak: "break-word" }}
                        />
                    )}
                    {has_attribute("origin_endpoint_hostname", data, sort) && (
                        <TextField source="origin_endpoint_hostname" label="Host" sx={{ wordBreak: "break-word" }} />
                    )}
                    {has_attribute("origin_source_file_short", data, sort) && (
                        <TextField source="origin_source_file_short" label="Source" sx={{ wordBreak: "break-word" }} />
                    )}
                    {has_attribute("origin_cloud_qualified_resource", data, sort) && (
                        <TextField
                            source="origin_cloud_qualified_resource"
                            label="Cloud resource"
                            sx={{ wordBreak: "break-word" }}
                        />
                    )}
                    {has_attribute("origin_kubernetes_qualified_resource", data, sort) && (
                        <TextField
                            source="origin_kubernetes_qualified_resource"
                            label="Kubernetes resource"
                            sx={{ wordBreak: "break-word" }}
                        />
                    )}
                    {isColumnVisible("scanner_name") && <TextField source="scanner_name" label="Scanner" />}
                    {isColumnVisible("last_observation_log") && (
                        <FunctionField<Observation>
                            label="Age"
                            sortBy="last_observation_log"
                            render={(record) => (record ? humanReadableDate(record.last_observation_log) : "")}
                        />
                    )}
                    {isColumnVisible("last_assessment") && has_attribute("last_assessment", data, sort) && (
                        <FunctionField<Observation>
                            label="Assessed"
                            sortBy="last_assessment"
                            render={(record) =>
                                record?.last_assessment ? humanReadableDate(record.last_assessment) : ""
                            }
                        />
                    )}
                    {isColumnVisible("has_potential_duplicates") && (!product || product.has_potential_duplicates) && (
                        <BooleanField source="has_potential_duplicates" label="Dupl." textAlign="center" />
                    )}
                    {isColumnVisible("update_impact_score") && has_attribute("update_impact_score", data, sort) && (
                        <TextField source="update_impact_score" label="Update impact score" />
                    )}
                </Datagrid>
            )}
        />
    );
};

const ObservationList = () => {
    setListIdentifier(IDENTIFIER_OBSERVATION_LIST);

    return (
        <ListBase
            perPage={getSettingRowsPerPage()}
            sort={{ field: "current_severity", order: "ASC" }}
            filterDefaultValues={{ current_status: OBSERVATION_STATUS_ACTIVE }}
            disableSyncWithLocation={false}
            storeKey="observations.list"
        >
            <ListHeader
                icon={observations.icon}
                title="Observations"
                actions={
                    <ListExportMenu
                        resource="observations"
                        title="Observations"
                        pivotTable
                        reportEntity="observations"
                    />
                }
            />
            <ListView
                pagination={<CustomPagination />}
                filters={<ObservationFilterBar saveQuery />}
                actions={false}
                sx={{ marginTop: 1 }}
            >
                <ObservationDatagrid bulkActionButtons={<BulkActionButtons />} />
            </ListView>
        </ListBase>
    );
};

export default ObservationList;
