import { Fragment } from "react";
import { CreateButton, Datagrid, List, SelectField, TextField, TopToolbar } from "react-admin";

import reports from ".";
import { getSettingListSize, getSettingRowsPerPage } from "../access_control/users/functions";
import { CustomPagination } from "../commons/custom_fields/CustomPagination";
import ListHeader from "../commons/layout/ListHeader";
import RunReportButton from "./RunReportButton";
import { REPORT_ENTITY_CHOICES } from "./functions";

const ListActions = () => (
    <TopToolbar>
        <CreateButton label="Add report" />
    </TopToolbar>
);

const ReportList = () => (
    <Fragment>
        <ListHeader icon={reports.icon} title="Reports" />
        <List
            perPage={getSettingRowsPerPage()}
            pagination={<CustomPagination />}
            sort={{ field: "name", order: "ASC" }}
            actions={<ListActions />}
            disableSyncWithLocation={false}
            storeKey="reports.list"
        >
            <Datagrid size={getSettingListSize()} rowClick="edit" bulkActionButtons={false}>
                <TextField source="name" sortable={false} />
                <SelectField source="entity" choices={REPORT_ENTITY_CHOICES} sortable={false} />
                <TextField source="format" sortable={false} />
                <TextField source="query" label="Filters and sort order" sortable={false} />
                <RunReportButton />
            </Datagrid>
        </List>
    </Fragment>
);

export default ReportList;
