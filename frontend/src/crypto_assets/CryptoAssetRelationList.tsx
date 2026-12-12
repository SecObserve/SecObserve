import { Paper, Typography } from "@mui/material";
import {
    Datagrid,
    Identifier,
    ListContextProvider,
    ResourceContextProvider,
    SelectField,
    TextField,
    useListController,
} from "react-admin";

import { getSettingListSize, getSettingRowsPerPage } from "../access_control/users/functions";
import { CustomPagination } from "../commons/custom_fields/CustomPagination";
import { has_attribute } from "../commons/functions";
import { CRYPTO_ASSET_TYPE_CHOICES } from "./types";

type CryptoAssetRelationListProps = {
    title: string;
    filter: object;
    showUsedIn?: boolean;
};

const showCryptoAsset = (id: Identifier) => {
    return "/crypto_assets/" + id + "/show";
};

const CryptoAssetRelationList = ({ title, filter, showUsedIn }: CryptoAssetRelationListProps) => {
    const listContext = useListController({
        filter: filter,
        perPage: getSettingRowsPerPage(),
        resource: "crypto_assets",
        sort: { field: "name", order: "ASC" },
        disableSyncWithLocation: true,
        storeKey: false,
    });

    if (listContext.isLoading || !listContext.total) {
        return null;
    }

    return (
        <Paper sx={{ marginBottom: 2, padding: 2 }}>
            <Typography variant="h6" sx={{ marginBottom: 1 }}>
                {title}
            </Typography>
            <ResourceContextProvider value="crypto_assets">
                <ListContextProvider value={listContext}>
                    <Datagrid size={getSettingListSize()} rowClick={showCryptoAsset} bulkActionButtons={false}>
                        <TextField source="name" />
                        <SelectField source="asset_type" label="Asset type" choices={CRYPTO_ASSET_TYPE_CHOICES} />
                        <TextField source="algorithm" />
                        {showUsedIn && has_attribute("used_by_names", listContext.data, undefined) && (
                            <TextField source="used_by_names" label="Used in" sortable={false} />
                        )}
                    </Datagrid>
                    {listContext.total > listContext.perPage && <CustomPagination />}
                </ListContextProvider>
            </ResourceContextProvider>
        </Paper>
    );
};

export default CryptoAssetRelationList;
