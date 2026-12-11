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
import { AutocompleteInputMedium } from "../commons/layout/themes";
import CryptoAssetBulkDeleteButton from "./CryptoAssetBulkDeleteButton";
import { CRYPTO_ASSET_TYPE_CHOICES } from "./types";

type CryptoAssetEmbeddedListProps = {
    product: any;
};

const showCryptoAsset = (id: Identifier) => {
    return "../../../../crypto_assets/" + id + "/show";
};

const CryptoAssetEmbeddedList = ({ product }: CryptoAssetEmbeddedListProps) => {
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
            <TextInput source="algorithm" alwaysOn />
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

    if (listContext.isLoading) {
        return <div>Loading...</div>;
    }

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
                        {product?.has_branches && <TextField source="branch_name" label="Branch / Version" />}
                        <TextField source="name" />
                        <SelectField source="asset_type" label="Asset type" choices={CRYPTO_ASSET_TYPE_CHOICES} />
                        <TextField source="algorithm" />
                        <NumberField source="key_size" label="Key size" />
                        <DateField source="not_valid_after" label="Not valid after" />
                        {product?.has_services && <TextField source="origin_service_name" label="Service" />}
                        <DateField source="last_change" showTime />
                    </Datagrid>
                    <CustomPagination />
                </div>
            </ListContextProvider>
        </ResourceContextProvider>
    );
};

export default CryptoAssetEmbeddedList;
