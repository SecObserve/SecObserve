import { Stack, Typography } from "@mui/material";
import {
    EditButton,
    FunctionField,
    PrevNextButtons,
    SelectField,
    Show,
    SimpleShowLayout,
    TextField,
    TopToolbar,
    useRecordContext,
} from "react-admin";

import reports from ".";
import { useStyles } from "../commons/layout/themes";
import RunReportButton from "./RunReportButton";
import { REPORT_ENTITY_CHOICES, renderFilters, renderSortOrder, useColumnChoices } from "./functions";

const ShowActions = () => (
    <TopToolbar>
        <Stack direction="row" spacing={1} sx={{ justifyContent: "space-between", alignItems: "center" }}>
            <PrevNextButtons linkType="show" sort={{ field: "name", order: "ASC" }} storeKey="reports.list" />
            <RunReportButton />
            <EditButton />
        </Stack>
    </TopToolbar>
);

// SimpleShowLayout takes the label from the props of its child, not from the FunctionField inside
const ColumnsField = ({ label }: { label: string }) => {
    const report = useRecordContext();
    const choices = useColumnChoices(report?.entity);
    const header = (column: string) => choices.find((choice) => choice.field === column)?.header ?? column;

    return (
        <FunctionField
            label={label}
            render={(record) =>
                record.columns?.length
                    ? record.columns.map((column: string) => <div key={column}>{header(column)}</div>)
                    : "All columns"
            }
        />
    );
};

const ReportShow = () => {
    const { classes } = useStyles();
    return (
        <Show actions={<ShowActions />}>
            <SimpleShowLayout>
                <Typography variant="h6" sx={{ alignItems: "center", display: "flex", marginBottom: 1 }}>
                    <reports.icon />
                    &nbsp;&nbsp;Report
                </Typography>
                <TextField source="name" className={classes.fontBigBold} />
                <SelectField source="entity" choices={REPORT_ENTITY_CHOICES} />
                <TextField source="format" />
                <FunctionField label="Filters" render={renderFilters} />
                <FunctionField label="Sort order" render={renderSortOrder} />
                <ColumnsField label="Columns" />
            </SimpleShowLayout>
        </Show>
    );
};

export default ReportShow;
