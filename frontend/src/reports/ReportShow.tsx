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
import { REPORT_ENTITY_CHOICES, useColumnChoices } from "./functions";

const ShowActions = () => (
    <TopToolbar>
        <Stack direction="row" spacing={1} sx={{ justifyContent: "space-between", alignItems: "center" }}>
            <PrevNextButtons linkType="show" sort={{ field: "name", order: "ASC" }} storeKey="reports.list" />
            <RunReportButton />
            <EditButton />
        </Stack>
    </TopToolbar>
);

const ColumnsField = () => {
    const report = useRecordContext();
    const choices = useColumnChoices(report?.entity);
    const header = (column: string) => choices.find((choice) => choice.field === column)?.header ?? column;

    return (
        <FunctionField
            label="Columns"
            render={(record) => (record.columns?.length ? record.columns.map(header).join(", ") : "All columns")}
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
                <TextField source="query" label="Filters and sort order" />
                <ColumnsField />
            </SimpleShowLayout>
        </Show>
    );
};

export default ReportShow;
