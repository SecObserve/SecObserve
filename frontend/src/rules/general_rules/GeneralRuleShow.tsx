import { Stack } from "@mui/material";
import { Fragment } from "react";
import { EditButton, PrevNextButtons, Show, TopToolbar, WithRecord, useRecordContext } from "react-admin";

import { PERMISSION_GENERAL_RULE_APPROVAL, PERMISSION_GENERAL_RULE_EDIT } from "../../access_control/types";
import { feature_general_rules_need_approval_enabled, has_instance_permission } from "../../commons/functions";
import GeneralRuleEvaluate from "../GeneralRuleEvaluate";
import RuleApproval from "../RuleApproval";
import RuleSimulation from "../RuleSimulation";
import { RuleShowComponent } from "../functions";
import { RULE_STATUS_NEEDS_APPROVAL } from "../types";

const ShowActions = () => {
    const rule = useRecordContext();
    return (
        <TopToolbar>
            <Stack direction="row" spacing={1} sx={{ justifyContent: "space-between", alignItems: "center" }}>
                <PrevNextButtons linkType="show" sort={{ field: "name", order: "ASC" }} storeKey="general_rules.list" />
                {rule?.approval_status == RULE_STATUS_NEEDS_APPROVAL &&
                    feature_general_rules_need_approval_enabled() &&
                    has_instance_permission(PERMISSION_GENERAL_RULE_APPROVAL) && (
                        <RuleApproval rule_id={rule.id} class="general_rules" />
                    )}
                {rule && has_instance_permission(PERMISSION_GENERAL_RULE_EDIT) && <RuleSimulation rule={rule} />}
                {rule && has_instance_permission(PERMISSION_GENERAL_RULE_EDIT) && <GeneralRuleEvaluate rule={rule} />}
                {has_instance_permission(PERMISSION_GENERAL_RULE_EDIT) && <EditButton />}
            </Stack>
        </TopToolbar>
    );
};

const GeneralRuleComponent = () => {
    return <WithRecord render={(rule) => <RuleShowComponent rule={rule} />} />;
};

const GeneralRuleShow = () => {
    return (
        <Show actions={<ShowActions />} component={GeneralRuleComponent}>
            <Fragment />
        </Show>
    );
};

export default GeneralRuleShow;
