import { Fragment } from "react";
import {
    BooleanField,
    BulkDeleteButton,
    ChipField,
    CreateButton,
    Datagrid,
    FieldProps,
    List,
    ReferenceField,
    ReferenceInput,
    TextField,
    TextInput,
    TopToolbar,
    WithRecord,
    useRecordContext,
} from "react-admin";

import general_rules from ".";
import {
    PERMISSION_GENERAL_RULE_CREATE,
    PERMISSION_GENERAL_RULE_DELETE,
    PERMISSION_GENERAL_RULE_EDIT,
} from "../../access_control/types";
import { getSettingListSize, getSettingRowsPerPage } from "../../access_control/users/functions";
import { CustomPagination } from "../../commons/custom_fields/CustomPagination";
import TextUrlField from "../../commons/custom_fields/TextUrlField";
import { feature_general_rules_need_approval_enabled, has_instance_permission } from "../../commons/functions";
import ListHeader from "../../commons/layout/ListHeader";
import { AutocompleteInputMedium } from "../../commons/layout/themes";
import GeneralRuleEvaluate from "../GeneralRuleEvaluate";
import RuleSimulation from "../RuleSimulation";
import { RULE_STATUS_CHOICES } from "../types";

function listFilters() {
    const filters = [
        <TextInput source="name" alwaysOn />,
        <ReferenceInput source="parser" reference="parsers" sort={{ field: "name", order: "ASC" }} alwaysOn>
            <AutocompleteInputMedium optionText="name" />
        </ReferenceInput>,
    ];
    if (feature_general_rules_need_approval_enabled()) {
        filters.push(
            <AutocompleteInputMedium
                source="approval_status"
                choices={RULE_STATUS_CHOICES}
                label="Approval status"
                alwaysOn
            />
        );
    }
    return filters;
}

const RuleNameURLField = (props: FieldProps) => {
    const record = useRecordContext(props);
    return record ? <TextUrlField text={record.name} url={get_rule_url(record.id)} /> : null;
};

function get_rule_url(rule_id: number): string {
    return `#/general_rules/${rule_id}/show`;
}

const BulkActionButtons = () => {
    return (
        <Fragment>
            {has_instance_permission(PERMISSION_GENERAL_RULE_DELETE) && <BulkDeleteButton mutationMode="pessimistic" />}
        </Fragment>
    );
};

const ListActions = () => {
    return <TopToolbar>{has_instance_permission(PERMISSION_GENERAL_RULE_CREATE) && <CreateButton />}</TopToolbar>;
};

const GeneralRuleList = () => {
    return (
        <Fragment>
            <ListHeader icon={general_rules.icon} title="General Rules" />
            <List
                perPage={getSettingRowsPerPage()}
                pagination={<CustomPagination />}
                filters={listFilters()}
                sort={{ field: "name", order: "ASC" }}
                actions={<ListActions />}
                disableSyncWithLocation={false}
                storeKey="general_rules.list"
            >
                <Datagrid
                    size={getSettingListSize()}
                    rowClick={false}
                    bulkActionButtons={has_instance_permission(PERMISSION_GENERAL_RULE_DELETE) && <BulkActionButtons />}
                >
                    <RuleNameURLField source="name" />
                    <ChipField source="type" />
                    {feature_general_rules_need_approval_enabled() && <ChipField source="approval_status" />}
                    <BooleanField source="enabled" textAlign="center" />
                    <TextField source="new_severity" />
                    <TextField source="new_status" />
                    <ReferenceField
                        source="parser"
                        reference="parsers"
                        link={false}
                        sx={{ "& a": { textDecoration: "none" } }}
                    />
                    <TextField source="scanner_prefix" />
                    <TextField source="title" label="Observation title" />
                    {has_instance_permission(PERMISSION_GENERAL_RULE_EDIT) && (
                        <WithRecord render={(rule) => <RuleSimulation rule={rule} />} />
                    )}
                    {has_instance_permission(PERMISSION_GENERAL_RULE_EDIT) && (
                        <WithRecord render={(rule) => <GeneralRuleEvaluate rule={rule} />} />
                    )}
                </Datagrid>
            </List>
        </Fragment>
    );
};

export default GeneralRuleList;
