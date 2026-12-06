import { useEffect, useState } from "react";
import { CheckboxGroupInput, SelectInput, TextInput, useNotify } from "react-admin";
import { useWatch } from "react-hook-form";
import { NavigateFunction } from "react-router-dom";

import { validate_required, validate_required_255 } from "../commons/custom_validators";
import { httpClient } from "../commons/ra-data-django-rest-framework";

export const REPORT_ENTITY_OBSERVATIONS = "observations";
export const REPORT_ENTITY_LICENSE_COMPONENTS = "license_components";

export const REPORT_ENTITY_CHOICES = [
    { id: REPORT_ENTITY_OBSERVATIONS, name: "Observations" },
    { id: REPORT_ENTITY_LICENSE_COMPONENTS, name: "License components" },
];

export const REPORT_FORMAT_CHOICES = [
    { id: "Excel", name: "Excel" },
    { id: "CSV", name: "CSV" },
];

// Opens the create page with the filters and sort order of the current list
export const saveAsReport = (navigate: NavigateFunction, entity: string, query: string) => {
    navigate("/reports/create", { state: { record: { entity, query, format: "Excel", columns: [] } } });
};

const ColumnsInput = () => {
    const entity = useWatch({ name: "entity" });
    const [choices, setChoices] = useState<{ field: string; header: string }[]>([]);
    const notify = useNotify();

    useEffect(() => {
        if (!entity) {
            setChoices([]);
            return;
        }
        httpClient(window.__RUNTIME_CONFIG__.API_BASE_URL + "/reports/columns/?entity=" + entity)
            .then((response) => setChoices(response.json))
            .catch((error) => notify(error.message, { type: "warning" }));
    }, [entity, notify]);

    return (
        <CheckboxGroupInput
            source="columns"
            choices={choices}
            optionValue="field"
            optionText="header"
            row={false}
            helperText="Exported in the order they are selected, all columns if none is selected"
            sx={{ "& .MuiFormGroup-root": { display: "grid", gridTemplateColumns: "repeat(3, 1fr)" } }}
        />
    );
};

export const ReportFields = () => (
    <>
        <TextInput source="name" validate={validate_required_255} sx={{ width: "40em" }} />
        <SelectInput source="entity" choices={REPORT_ENTITY_CHOICES} validate={validate_required} />
        <SelectInput source="format" choices={REPORT_FORMAT_CHOICES} validate={validate_required} />
        <TextInput
            source="query"
            label="Filters and sort order"
            helperText="Query string of the list, use 'Save as report' in the export menu of a list"
            multiline
            sx={{ width: "40em" }}
        />
        <ColumnsInput />
    </>
);
