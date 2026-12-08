import { Create, SimpleForm } from "react-admin";

import { ReportFields } from "./functions";

const ReportCreate = () => (
    <Create redirect="show">
        <SimpleForm warnWhenUnsavedChanges>
            <ReportFields />
        </SimpleForm>
    </Create>
);

export default ReportCreate;
