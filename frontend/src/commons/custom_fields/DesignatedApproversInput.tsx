import { ReferenceArrayInput } from "react-admin";

import { getUserOptionText } from "../functions";
import { AutocompleteArrayInputWide } from "../layout/themes";

interface DesignatedApproversInputProps {
    helperText: string;
}

export const DesignatedApproversInput = ({ helperText }: DesignatedApproversInputProps) => (
    <ReferenceArrayInput
        source="assessment_approvers"
        reference="users"
        queryOptions={{ meta: { api_resource: "user_names" } }}
        sort={{ field: "full_name", order: "ASC" }}
    >
        <AutocompleteArrayInputWide
            label="Designated approvers"
            helperText={helperText}
            optionText={getUserOptionText}
        />
    </ReferenceArrayInput>
);
