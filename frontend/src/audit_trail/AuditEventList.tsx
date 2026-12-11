import { Fragment, useEffect } from "react";
import {
    ChipField,
    Datagrid,
    FilterForm,
    List,
    ReferenceInput,
    SelectInput,
    TextField,
    TextInput,
    WithListContext,
    useListContext,
} from "react-admin";

import audit_trail from ".";
import { getSettingListSize, getSettingRowsPerPage } from "../access_control/users/functions";
import { CustomPagination } from "../commons/custom_fields/CustomPagination";
import { DateField } from "../commons/custom_fields/DateField";
import { DateRangeFilter } from "../commons/custom_fields/DateRangeFilter";
import { ProductReferenceInput } from "../commons/custom_fields/ProductReferenceInput";
import { validate_required } from "../commons/custom_validators";
import { getUserOptionText, has_attribute } from "../commons/functions";
import ListHeader from "../commons/layout/ListHeader";
import { AutocompleteInputMedium } from "../commons/layout/themes";
import { ChangesExpand, hasChanges } from "./ProductAuditEventEmbeddedList";
import { ALL_OBJECT_TYPE_CHOICES, INSTANCE_OBJECT_TYPE_CHOICES, OBJECT_TYPE_CHOICES } from "./types";

const getObjectTypeChoices = (scope: string) => {
    if (scope === "instance") return INSTANCE_OBJECT_TYPE_CHOICES;
    if (scope === "product") return OBJECT_TYPE_CHOICES;
    return ALL_OBJECT_TYPE_CHOICES;
};

const getListFilters = (scope: string) => [
    <SelectInput
        key="scope"
        source="scope"
        // required removes the empty choice, the label element avoids the asterisk of required fields
        label={<span>Scope</span>}
        validate={validate_required}
        choices={[
            { id: "all", name: "All" },
            { id: "instance", name: "Instance" },
            { id: "product", name: "Product" },
        ]}
        alwaysOn
    />,
    // Instance events have no product
    ...(scope === "instance"
        ? []
        : [
              <ProductReferenceInput key="product" alwaysOn />,
              <TextInput key="product_name" source="product_name" label="Product name" alwaysOn />,
          ]),
    <DateRangeFilter key="date" fields={[{ source: "created", label: "Created" }]} alwaysOn />,
    <AutocompleteInputMedium
        key="object_type"
        source="object_type"
        label="Object type"
        choices={getObjectTypeChoices(scope)}
        alwaysOn
    />,
    <TextInput key="q" source="q" label="Name" alwaysOn />,
    <ReferenceInput
        key="user"
        source="user"
        reference="users"
        queryOptions={{ meta: { api_resource: "user_names" } }}
        sort={{ field: "full_name", order: "ASC" }}
        alwaysOn
    >
        <AutocompleteInputMedium optionText={getUserOptionText} />
    </ReferenceInput>,
];

const AuditEventFilters = () => {
    const { filterValues, displayedFilters, setFilters } = useListContext();
    const { scope, object_type } = filterValues;

    useEffect(() => {
        // An object type of another scope would match no events and cannot be shown by the autocomplete
        if (object_type && !getObjectTypeChoices(scope).some((choice) => choice.id === object_type)) {
            setFilters({ ...filterValues, object_type: undefined }, displayedFilters);
        }
    }, [scope, object_type, filterValues, displayedFilters, setFilters]);

    return <FilterForm filters={getListFilters(scope)} />;
};

const AuditEventList = () => {
    return (
        <Fragment>
            <ListHeader icon={audit_trail.icon} title="Audit Trail" />
            <List
                perPage={getSettingRowsPerPage()}
                pagination={<CustomPagination />}
                filters={<AuditEventFilters />}
                filterDefaultValues={{ scope: "all" }}
                sort={{ field: "created", order: "DESC" }}
                disableSyncWithLocation={false}
                storeKey="audit_events.list"
                actions={false}
            >
                <WithListContext
                    render={({ data, sort }) => (
                        <Datagrid
                            size={getSettingListSize()}
                            bulkActionButtons={false}
                            rowClick="expand"
                            expand={<ChangesExpand />}
                            isRowExpandable={hasChanges}
                            expandSingle
                        >
                            {has_attribute("product_name", data, sort) && (
                                <TextField source="product_name" label="Product" />
                            )}
                            <DateField source="created" showTime />
                            <ChipField source="object_type" label="Object type" />
                            <TextField source="object_name" label="Name" />
                            <TextField source="action" />
                            <TextField source="user_full_name" label="User" />
                        </Datagrid>
                    )}
                />
            </List>
        </Fragment>
    );
};

export default AuditEventList;
