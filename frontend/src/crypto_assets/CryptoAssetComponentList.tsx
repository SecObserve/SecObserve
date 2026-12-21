import { Paper, Typography } from "@mui/material";
import { Datagrid, ListContextProvider, RaRecord, TextField, useList } from "react-admin";

import { getSettingListSize } from "../access_control/users/functions";

type CryptoAssetComponentListProps = {
    title: string;
    componentRelations: RaRecord[];
    relationType: string;
};

const showLicenseComponent = (_id: unknown, _resource: unknown, record: RaRecord) => {
    return "/license_components/" + record.license_component + "/show";
};

// Components that provide or use a crypto asset, the relations come with the crypto asset
const CryptoAssetComponentList = ({ title, componentRelations, relationType }: CryptoAssetComponentListProps) => {
    const listContext = useList({
        data: componentRelations.filter((relation) => relation.relation_type === relationType),
        perPage: 1000,
    });

    if (!listContext.total) {
        return null;
    }

    return (
        <Paper sx={{ marginBottom: 2, padding: 2 }}>
            <Typography variant="h6" sx={{ marginBottom: 1 }}>
                {title}
            </Typography>
            <ListContextProvider value={listContext}>
                <Datagrid size={getSettingListSize()} rowClick={showLicenseComponent} bulkActionButtons={false}>
                    <TextField source="component_name_version" label="Component" sortable={false} />
                    <TextField source="component_purl" label="PURL" sortable={false} />
                </Datagrid>
            </ListContextProvider>
        </Paper>
    );
};

export default CryptoAssetComponentList;
