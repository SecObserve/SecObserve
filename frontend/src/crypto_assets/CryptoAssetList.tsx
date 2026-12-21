import { Fragment } from "react";
import {
    Datagrid,
    List,
    NumberField,
    SelectField,
    TextField,
    TextInput,
    TopToolbar,
    WithListContext,
} from "react-admin";

import crypto_assets from ".";
import { getSettingListSize, getSettingRowsPerPage } from "../access_control/users/functions";
import { CustomPagination } from "../commons/custom_fields/CustomPagination";
import { DateField } from "../commons/custom_fields/DateField";
import ListExportMenu from "../commons/custom_fields/ListExportMenu";
import { ProductGroupReferenceInput } from "../commons/custom_fields/ProductGroupReferenceInput";
import { ProductReferenceInput } from "../commons/custom_fields/ProductReferenceInput";
import { has_attribute } from "../commons/functions";
import ListHeader from "../commons/layout/ListHeader";
import { AutocompleteInputMedium } from "../commons/layout/themes";
import { REPORT_ENTITY_CRYPTO_ASSETS } from "../reports/functions";
import { IDENTIFIER_CRYPTO_ASSET_LIST, setListIdentifier } from "./functions";
import {
    CRYPTO_ASSET_TYPE_CHOICES,
    CRYPTO_MATERIAL_TYPE_CHOICES,
    CRYPTO_PRIMITIVE_CHOICES,
    NIST_QUANTUM_SECURITY_LEVEL_CHOICES,
} from "./types";

// Same order as the columns
const listFilters = [
    <TextInput source="name" alwaysOn />,
    <AutocompleteInputMedium source="asset_type" label="Asset type" choices={CRYPTO_ASSET_TYPE_CHOICES} alwaysOn />,
    <AutocompleteInputMedium
        source="material_type"
        label="Material type"
        choices={CRYPTO_MATERIAL_TYPE_CHOICES}
        alwaysOn
    />,
    <ProductReferenceInput alwaysOn />,
    <ProductGroupReferenceInput alwaysOn />,
    <TextInput source="branch_name" label="Branch / Version" alwaysOn />,
    <TextInput source="algorithm" alwaysOn />,
    <AutocompleteInputMedium
        source="nist_quantum_security_level"
        label="Quantum level"
        choices={NIST_QUANTUM_SECURITY_LEVEL_CHOICES}
        alwaysOn
    />,
    <TextInput source="provided_by_component" label="Provided by component" alwaysOn />,
    <TextInput source="used_by_component" label="Used by component" alwaysOn />,
];

const CryptoAssetList = () => {
    setListIdentifier(IDENTIFIER_CRYPTO_ASSET_LIST);

    return (
        <Fragment>
            <ListHeader icon={crypto_assets.icon} title="Crypto Assets" />
            <List
                perPage={getSettingRowsPerPage()}
                pagination={<CustomPagination />}
                filters={listFilters}
                sort={{ field: "name", order: "ASC" }}
                disableSyncWithLocation={false}
                actions={
                    <TopToolbar>
                        <ListExportMenu
                            resource="crypto_assets"
                            title="Crypto Assets"
                            reportEntity={REPORT_ENTITY_CRYPTO_ASSETS}
                        />
                    </TopToolbar>
                }
                storeKey="crypto_assets.list"
            >
                <WithListContext
                    render={({ data, sort }) => (
                        <Datagrid size={getSettingListSize()} rowClick="show" bulkActionButtons={false}>
                            <TextField source="name" />
                            {has_attribute("asset_type", data, sort) && (
                                <SelectField
                                    source="asset_type"
                                    label="Asset type"
                                    choices={CRYPTO_ASSET_TYPE_CHOICES}
                                />
                            )}
                            {has_attribute("material_type", data, sort) && (
                                <SelectField
                                    source="material_type"
                                    label="Material type"
                                    choices={CRYPTO_MATERIAL_TYPE_CHOICES}
                                />
                            )}
                            <TextField source="product_name" label="Product" />
                            {has_attribute("product_group_name", data, sort) && (
                                <TextField source="product_group_name" label="Group" />
                            )}
                            {has_attribute("branch_name", data, sort) && (
                                <TextField source="branch_name" label="Branch / Version" />
                            )}
                            {has_attribute("algorithm", data, sort) && <TextField source="algorithm" />}
                            {has_attribute("primitive", data, sort) && (
                                <SelectField source="primitive" choices={CRYPTO_PRIMITIVE_CHOICES} />
                            )}
                            {has_attribute("algorithm_family", data, sort) && (
                                <TextField source="algorithm_family" label="Algorithm family" />
                            )}
                            {has_attribute("key_size", data, sort) && (
                                <NumberField source="key_size" label="Key size" />
                            )}
                            {has_attribute("nist_quantum_security_level", data, sort) && (
                                <NumberField source="nist_quantum_security_level" label="Quantum level" />
                            )}
                            {has_attribute("not_valid_after", data, sort) && (
                                <DateField source="not_valid_after" label="Not valid after" />
                            )}
                            {has_attribute("origin_service_name", data, sort) && (
                                <TextField source="origin_service_name" label="Service" />
                            )}
                            <DateField source="last_change" showTime />
                        </Datagrid>
                    )}
                />
            </List>
        </Fragment>
    );
};

export default CryptoAssetList;
