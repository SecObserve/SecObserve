import {
    Datagrid,
    FilterForm,
    Identifier,
    ListContextProvider,
    NumberField,
    ResourceContextProvider,
    SelectField,
    TextField,
    TextInput,
    useListController,
} from "react-admin";

import { PERMISSION_CRYPTO_ASSET_DELETE } from "../access_control/types";
import { getSettingListSize, getSettingRowsPerPage } from "../access_control/users/functions";
import { BranchReferenceInput } from "../commons/custom_fields/BranchReferenceInput";
import { CustomPagination } from "../commons/custom_fields/CustomPagination";
import { DateField } from "../commons/custom_fields/DateField";
import { ServiceReferenceInput } from "../commons/custom_fields/ServiceReferenceInput";
import { has_attribute } from "../commons/functions";
import { AutocompleteInputMedium } from "../commons/layout/themes";
import { usePublishFilterValues } from "../core/products/FilterValuesContext";
import { REPORT_ENTITY_CRYPTO_ASSETS } from "../reports/functions";
import CryptoAssetBulkDeleteButton from "./CryptoAssetBulkDeleteButton";
import { IDENTIFIER_CRYPTO_ASSET_EMBEDDED_LIST, setListIdentifier } from "./functions";
import {
    CRYPTO_ASSET_TYPE_CHOICES,
    CRYPTO_MATERIAL_TYPE_CHOICES,
    CRYPTO_PRIMITIVE_CHOICES,
    NIST_QUANTUM_SECURITY_LEVEL_CHOICES,
} from "./types";

type CryptoAssetEmbeddedListProps = {
    product: any;
};

const showCryptoAsset = (id: Identifier) => {
    return "../../../../crypto_assets/" + id + "/show";
};

const CryptoAssetEmbeddedList = ({ product }: CryptoAssetEmbeddedListProps) => {
    setListIdentifier(IDENTIFIER_CRYPTO_ASSET_EMBEDDED_LIST);

    function listFilters() {
        const filters = [];
        if (product?.has_branches) {
            filters.push(<BranchReferenceInput source="branch" product={product.id} alwaysOn />);
        }
        filters.push(
            <TextInput source="name" alwaysOn />,
            <AutocompleteInputMedium
                source="asset_type"
                label="Asset type"
                choices={CRYPTO_ASSET_TYPE_CHOICES}
                alwaysOn
            />,
            <AutocompleteInputMedium
                source="material_type"
                label="Material type"
                choices={CRYPTO_MATERIAL_TYPE_CHOICES}
                alwaysOn
            />,
            <TextInput source="algorithm" alwaysOn />,
            <AutocompleteInputMedium
                source="nist_quantum_security_level"
                label="Quantum level"
                choices={NIST_QUANTUM_SECURITY_LEVEL_CHOICES}
                alwaysOn
            />,
            <TextInput source="provided_by_component" label="Provided by component" alwaysOn />,
            <TextInput source="used_by_component" label="Used by component" alwaysOn />
        );
        if (product?.has_services) {
            filters.push(<ServiceReferenceInput source="origin_service" product={product.id} alwaysOn />);
        }
        return filters;
    }

    const listContext = useListController({
        filter: { product: Number(product.id) },
        filterDefaultValues: { branch: product.repository_default_branch },
        perPage: getSettingRowsPerPage(),
        resource: "crypto_assets",
        sort: { field: "name", order: "ASC" },
        disableSyncWithLocation: true,
        storeKey: "crypto_assets.embedded",
    });

    usePublishFilterValues(REPORT_ENTITY_CRYPTO_ASSETS, listContext.filterValues, listContext.sort);

    if (listContext.isLoading) {
        return <div>Loading...</div>;
    }

    const { data, sort } = listContext;

    return (
        <ResourceContextProvider value="crypto_assets">
            <ListContextProvider value={listContext}>
                <div style={{ width: "100%" }}>
                    <FilterForm filters={listFilters()} />
                    <Datagrid
                        size={getSettingListSize()}
                        rowClick={showCryptoAsset}
                        bulkActionButtons={
                            product?.permissions?.includes(PERMISSION_CRYPTO_ASSET_DELETE) && (
                                <CryptoAssetBulkDeleteButton product={product} />
                            )
                        }
                    >
                        {product?.has_branches && has_attribute("branch_name", data, sort) && (
                            <TextField source="branch_name" label="Branch / Version" />
                        )}
                        <TextField source="name" />
                        {has_attribute("asset_type", data, sort) && (
                            <SelectField source="asset_type" label="Asset type" choices={CRYPTO_ASSET_TYPE_CHOICES} />
                        )}
                        {has_attribute("material_type", data, sort) && (
                            <SelectField
                                source="material_type"
                                label="Material type"
                                choices={CRYPTO_MATERIAL_TYPE_CHOICES}
                            />
                        )}
                        {has_attribute("algorithm", data, sort) && <TextField source="algorithm" />}
                        {has_attribute("primitive", data, sort) && (
                            <SelectField source="primitive" choices={CRYPTO_PRIMITIVE_CHOICES} />
                        )}
                        {has_attribute("algorithm_family", data, sort) && (
                            <TextField source="algorithm_family" label="Algorithm family" />
                        )}
                        {has_attribute("key_size", data, sort) && <NumberField source="key_size" label="Key size" />}
                        {has_attribute("nist_quantum_security_level", data, sort) && (
                            <NumberField source="nist_quantum_security_level" label="Quantum level" />
                        )}
                        {has_attribute("not_valid_after", data, sort) && (
                            <DateField source="not_valid_after" label="Not valid after" />
                        )}
                        {product?.has_services && has_attribute("origin_service_name", data, sort) && (
                            <TextField source="origin_service_name" label="Service" />
                        )}
                        <DateField source="last_change" showTime />
                    </Datagrid>
                    <CustomPagination />
                </div>
            </ListContextProvider>
        </ResourceContextProvider>
    );
};

export default CryptoAssetEmbeddedList;
