import { ReactElement } from "react";
import {
    AutocompleteArrayInput,
    AutocompleteInput,
    NullableBooleanInput,
    NumberInput,
    ReferenceInput,
    TextInput,
} from "react-admin";

import { OBSERVATION_OPTIONAL_COLUMNS } from "../../access_control/users/functions";
import { BranchReferenceInput } from "../../commons/custom_fields/BranchReferenceInput";
import { DateRangeFilter } from "../../commons/custom_fields/DateRangeFilter";
import { FilterBar, SecondaryFilter } from "../../commons/custom_fields/FilterBar";
import { ProductGroupReferenceInput } from "../../commons/custom_fields/ProductGroupReferenceInput";
import { ProductReferenceInput } from "../../commons/custom_fields/ProductReferenceInput";
import { ServiceReferenceInput } from "../../commons/custom_fields/ServiceReferenceInput";
import { TextInputAutoWidth } from "../../commons/custom_fields/TextInputAutoWidth";
import { feature_exploit_information, feature_full_text_search } from "../../commons/functions";
import { AutocompleteInputMedium } from "../../commons/layout/themes";
import {
    LAST_ASSESSMENT_STATUS_CHOICES,
    OBSERVATION_SEVERITY_CHOICES,
    OBSERVATION_STATUS_CHOICES,
    PURL_TYPE_CHOICES,
    Product,
} from "../types";
import ObservationColumnsButton from "./ObservationColumnsButton";

const ORIGIN = "Origin";
const SCAN = "Scan";
const TRIAGE = "Triage";

// Without a product, all filters are offered; with a product only those for the data the product has.
// product_filters replace the filters for product and product group, e.g. in the observations of a product group.
// hide_component leaves out the filters for the component, e.g. in the observations of a component.
export function observationFilters(
    product?: Product,
    review = false,
    product_filters?: ReactElement[],
    hide_component = false
) {
    const primary: ReactElement[] = [];
    const secondary: SecondaryFilter[] = [];

    if (product?.has_branches) {
        primary.push(<BranchReferenceInput source="branch" product={product.id} alwaysOn autoWidth />);
    }
    if (feature_full_text_search()) {
        primary.push(<TextInputAutoWidth source="full_text_search" label="Full text search" alwaysOn />);
    }
    primary.push(
        <TextInputAutoWidth source="title" alwaysOn />,
        <AutocompleteArrayInput
            source="current_severity"
            label="Severity"
            choices={OBSERVATION_SEVERITY_CHOICES}
            alwaysOn
        />
    );
    if (!review) {
        primary.push(
            <AutocompleteArrayInput
                source="current_status"
                label="Status"
                choices={OBSERVATION_STATUS_CHOICES}
                alwaysOn
            />
        );
    }

    if (!product) {
        primary.push(
            ...(product_filters ?? [
                <ProductReferenceInput key="product" alwaysOn autoWidth />,
                <ProductGroupReferenceInput key="product_group" alwaysOn autoWidth />,
            ]),
            <TextInputAutoWidth source="branch_name" label="Branch / Version" alwaysOn />
        );
    }

    primary.push(
        <DateRangeFilter
            key="date"
            fields={[
                { source: "created", label: "Created" },
                { source: "last_observation_log", label: "Last change" },
                { source: "import_last_seen", label: "Last seen" },
            ]}
            alwaysOn
        />
    );

    secondary.push(
        ...originFilters(product, hide_component),
        { column: SCAN, input: <TextInput source="scanner" label="Scanner" /> },
        { column: SCAN, input: <TextInput source="upload_filename" label="Filename" /> },
        { column: SCAN, input: <TextInput source="api_configuration_name" label="API configuration" /> }
    );

    secondary.push({ column: TRIAGE, input: <NullableBooleanInput source="assessed" label="Assessed" /> });
    // For a product, only when its assessments need approval
    if (!review && (!product || product.assessments_need_approval || product.product_group_assessments_need_approval)) {
        secondary.push({
            column: TRIAGE,
            input: (
                <AutocompleteInput
                    source="last_assessment_status"
                    label="Assessment status"
                    choices={LAST_ASSESSMENT_STATUS_CHOICES}
                />
            ),
        });
    }
    if (!product || product.has_priorities) {
        secondary.push({
            column: TRIAGE,
            input: <NumberInput source="current_priority" label="Priority" step={1} min={1} max={99} />,
        });
    }
    if (!product || product.has_potential_duplicates) {
        secondary.push({
            column: TRIAGE,
            input: <NullableBooleanInput source="has_potential_duplicates" label="Duplicates" />,
        });
    }
    if (!product || product.has_component) {
        secondary.push({ column: TRIAGE, input: <TextInput source="vulnerability_id" label="Vulnerability ID" /> });
        if (feature_exploit_information()) {
            secondary.push({
                column: TRIAGE,
                input: <NullableBooleanInput source="cve_known_exploited" label="CVE exploited" />,
            });
        }
        secondary.push({
            column: TRIAGE,
            input: <NullableBooleanInput source="fix_available" label="Fix available" />,
        });
    }
    if (product?.security_gate_passed != null) {
        secondary.push({
            column: TRIAGE,
            input: <NullableBooleanInput source="fails_security_gate" label="Fails security gate" />,
        });
    }

    return { primary, secondary };
}

// The filters for the origin of observations, also used by the list of assessments to be approved.
// Without a product, all are offered; with a product only those for the data the product has.
export function originFilters(product?: Product, hide_component = false): SecondaryFilter[] {
    const filters: SecondaryFilter[] = [];

    if (!product) {
        filters.push({ column: ORIGIN, input: <TextInput source="origin_service_name" label="Service" /> });
    } else if (product.has_services) {
        filters.push({
            column: ORIGIN,
            label: "Service",
            input: <ServiceReferenceInput source="origin_service" product={product.id} alwaysOn />,
            reference: "services",
        });
    }
    if (!hide_component && (!product || product.has_component)) {
        filters.push(
            { column: ORIGIN, input: <TextInput source="origin_component_name_version" label="Component" /> },
            {
                column: ORIGIN,
                input: product ? (
                    <ReferenceInput
                        source="origin_component_purl_type"
                        reference="purl_types"
                        filter={{ product: product.id, for_observations: true }}
                    >
                        <AutocompleteInputMedium optionText="name" label="Ecosystem" />
                    </ReferenceInput>
                ) : (
                    <AutocompleteInput
                        source="origin_component_purl_type"
                        label="Ecosystem"
                        choices={PURL_TYPE_CHOICES}
                    />
                ),
                label: "Ecosystem",
            }
        );
    }
    if (!product || product.has_docker_image) {
        filters.push({
            column: ORIGIN,
            input: <TextInput source="origin_docker_image_name_tag_short" label="Container" />,
        });
    }
    if (!product || product.has_endpoint) {
        filters.push({ column: ORIGIN, input: <TextInput source="origin_endpoint_hostname" label="Host" /> });
    }
    if (!product || product.has_source) {
        filters.push({ column: ORIGIN, input: <TextInput source="origin_source_file" label="Source" /> });
    }
    if (!product || product.has_cloud_resource) {
        filters.push({
            column: ORIGIN,
            input: <TextInput source="origin_cloud_qualified_resource" label="Cloud resource" />,
        });
    }
    if (!product || product.has_kubernetes_resource) {
        filters.push({
            column: ORIGIN,
            input: <TextInput source="origin_kubernetes_qualified_resource" label="Kubernetes resource" />,
        });
    }

    return filters;
}

// Only the optional columns the list can show are offered. A review list has no update impact score,
// and it only shows the potential duplicates for a product that has them.
function offeredColumns(product?: Product, review = false) {
    return OBSERVATION_OPTIONAL_COLUMNS.filter(({ name }) => {
        if (name === "has_potential_duplicates") {
            return product ? product.has_potential_duplicates : !review;
        }
        if (name === "update_impact_score") {
            return !review;
        }
        return true;
    });
}

interface ObservationFilterBarProps {
    product?: Product;
    review?: boolean;
    product_filters?: ReactElement[];
    hideComponent?: boolean;
    saveQuery?: boolean;
}

export const ObservationFilterBar = ({
    product,
    review,
    product_filters,
    hideComponent,
    saveQuery,
}: ObservationFilterBarProps) => {
    const { primary, secondary } = observationFilters(product, review, product_filters, hideComponent);
    return (
        <FilterBar
            filters={primary}
            moreFilters={secondary}
            saveQuery={saveQuery}
            actions={<ObservationColumnsButton columns={offeredColumns(product, review)} />}
        />
    );
};
