import { Stack, Typography } from "@mui/material";
import {
    ChipField,
    EditButton,
    FunctionField,
    Labeled,
    PrevNextButtons,
    ReferenceArrayField,
    SelectField,
    Show,
    SimpleShowLayout,
    SingleFieldList,
    TextField,
    TopToolbar,
    WithRecord,
    useRecordContext,
} from "react-admin";

import reports from ".";
import { useStyles } from "../commons/layout/themes";
import RunReportButton from "./RunReportButton";
import { REPORT_ENTITY_CHOICES, renderFilters, renderSortOrder, useColumnChoices } from "./functions";

const ShowActions = () => {
    const report = useRecordContext();
    return (
        <TopToolbar>
            <Stack direction="row" spacing={1} sx={{ justifyContent: "space-between", alignItems: "center" }}>
                <PrevNextButtons linkType="show" sort={{ field: "name", order: "ASC" }} storeKey="reports.list" />
                <RunReportButton />
                {/* Only the owner may change a report */}
                {report && !report.shared_by && <EditButton />}
            </Stack>
        </TopToolbar>
    );
};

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
                <WithRecord
                    render={(report) =>
                        report.shared_by ? (
                            <Labeled label="Shared by">
                                <TextField source="shared_by" />
                            </Labeled>
                        ) : (
                            <Stack spacing={2}>
                                {report.shared_with?.length > 0 && (
                                    <Labeled label="Shared with users">
                                        <ReferenceArrayField
                                            source="shared_with"
                                            reference="users"
                                            queryOptions={{ meta: { api_resource: "user_names" } }}
                                        >
                                            <SingleFieldList linkType={false} sx={{ gap: 1 }}>
                                                <ChipField source="full_name" size="small" />
                                            </SingleFieldList>
                                        </ReferenceArrayField>
                                    </Labeled>
                                )}
                                {report.shared_with_authorization_groups?.length > 0 && (
                                    <Labeled label="Shared with authorization groups">
                                        <ReferenceArrayField
                                            source="shared_with_authorization_groups"
                                            reference="authorization_groups"
                                            queryOptions={{ meta: { api_resource: "authorization_group_names" } }}
                                        >
                                            <SingleFieldList linkType={false} sx={{ gap: 1 }}>
                                                <ChipField source="name" size="small" />
                                            </SingleFieldList>
                                        </ReferenceArrayField>
                                    </Labeled>
                                )}
                            </Stack>
                        )
                    }
                />
            </SimpleShowLayout>
        </Show>
    );
};

export default ReportShow;
