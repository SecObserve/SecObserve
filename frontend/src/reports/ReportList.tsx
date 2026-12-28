import { Fragment } from "react";
import {
    Datagrid,
    FunctionField,
    List,
    NullableBooleanInput,
    ReferenceInput,
    SelectField,
    TextField,
    TextInput,
    WithListContext,
} from "react-admin";

import reports from ".";
import { getSettingListSize, getSettingRowsPerPage } from "../access_control/users/functions";
import { CustomPagination } from "../commons/custom_fields/CustomPagination";
import { getUserOptionText, has_attribute } from "../commons/functions";
import ListHeader from "../commons/layout/ListHeader";
import { AutocompleteInputMedium } from "../commons/layout/themes";
import RunReportButton from "./RunReportButton";
import ShowListButton from "./ShowListButton";
import { REPORT_ENTITY_CHOICES, REPORT_FORMAT_CHOICES, renderFiltersShort, renderSortOrder } from "./functions";

const listFilters = [
    <TextInput source="name" alwaysOn />,
    <AutocompleteInputMedium source="entity" choices={REPORT_ENTITY_CHOICES} alwaysOn />,
    <AutocompleteInputMedium source="report_format" label="Format" choices={REPORT_FORMAT_CHOICES} alwaysOn />,
    <NullableBooleanInput source="shared" label="Shared" alwaysOn />,
    <ReferenceInput
        source="shared_by"
        reference="users"
        queryOptions={{ meta: { api_resource: "user_names" } }}
        sort={{ field: "full_name", order: "ASC" }}
        alwaysOn
    >
        <AutocompleteInputMedium label="Shared by" optionText={getUserOptionText} />
    </ReferenceInput>,
];

const ReportList = () => (
    <Fragment>
        <ListHeader icon={reports.icon} title="Reports" />
        <List
            perPage={getSettingRowsPerPage()}
            pagination={<CustomPagination />}
            filters={listFilters}
            sort={{ field: "name", order: "ASC" }}
            actions={false}
            empty={false}
            disableSyncWithLocation={false}
            storeKey="reports.list"
        >
            <WithListContext
                render={({ data, sort }) => (
                    <Datagrid size={getSettingListSize()} rowClick="show" bulkActionButtons={false}>
                        <TextField source="name" />
                        <SelectField source="entity" choices={REPORT_ENTITY_CHOICES} />
                        <TextField source="format" />
                        <FunctionField label="Filters" render={renderFiltersShort} sortable={false} />
                        <FunctionField label="Sort order" render={renderSortOrder} sortable={false} />
                        {has_attribute("shared_by", data, sort) && (
                            <TextField source="shared_by" label="Shared by" sortable={false} />
                        )}
                        <RunReportButton />
                        <ShowListButton />
                    </Datagrid>
                )}
            />
        </List>
    </Fragment>
);

export default ReportList;
