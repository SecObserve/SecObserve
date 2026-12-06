import { Fragment } from "react";
import { Datagrid, FunctionField, List, SelectField, TextField } from "react-admin";

import reports from ".";
import { getSettingListSize, getSettingRowsPerPage } from "../access_control/users/functions";
import { CustomPagination } from "../commons/custom_fields/CustomPagination";
import ListHeader from "../commons/layout/ListHeader";
import RunReportButton from "./RunReportButton";
import { REPORT_ENTITY_CHOICES, renderFilters, renderSortOrder } from "./functions";

const ReportList = () => (
    <Fragment>
        <ListHeader icon={reports.icon} title="Reports" />
        <List
            perPage={getSettingRowsPerPage()}
            pagination={<CustomPagination />}
            sort={{ field: "name", order: "ASC" }}
            actions={false}
            empty={false}
            disableSyncWithLocation={false}
            storeKey="reports.list"
        >
            <Datagrid size={getSettingListSize()} rowClick="show" bulkActionButtons={false}>
                <TextField source="name" sortable={false} />
                <SelectField source="entity" choices={REPORT_ENTITY_CHOICES} sortable={false} />
                <TextField source="format" sortable={false} />
                <FunctionField label="Filters" render={renderFilters} sortable={false} />
                <FunctionField label="Sort order" render={renderSortOrder} sortable={false} />
                <RunReportButton />
            </Datagrid>
        </List>
    </Fragment>
);

export default ReportList;
