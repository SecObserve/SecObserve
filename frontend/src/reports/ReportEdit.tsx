import { DeleteButton, Edit, SaveButton, SimpleForm, Toolbar } from "react-admin";

import { ReportFields } from "./functions";

const CustomToolbar = () => (
    <Toolbar sx={{ display: "flex", justifyContent: "space-between" }}>
        <SaveButton />
        <DeleteButton mutationMode="pessimistic" />
    </Toolbar>
);

const ReportEdit = () => (
    <Edit redirect="show" mutationMode="pessimistic">
        <SimpleForm warnWhenUnsavedChanges toolbar={<CustomToolbar />}>
            <ReportFields />
        </SimpleForm>
    </Edit>
);

export default ReportEdit;
