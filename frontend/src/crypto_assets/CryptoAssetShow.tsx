import { Box, Paper, Stack, Typography } from "@mui/material";
import { JsonViewer, JsonViewerTheme } from "@textea/json-viewer";
import { Fragment } from "react";
import {
    Labeled,
    NumberField,
    PrevNextButtons,
    SelectField,
    Show,
    TextField,
    TopToolbar,
    WithRecord,
    useRecordContext,
} from "react-admin";

import crypto_assets from ".";
import { getResolvedSettingTheme } from "../access_control/users/functions";
import { DateField } from "../commons/custom_fields/DateField";
import { useStyles } from "../commons/layout/themes";
import CryptoAssetComponentList from "./CryptoAssetComponentList";
import CryptoAssetRelationList from "./CryptoAssetRelationList";
import CryptoAssetShowAside from "./CryptoAssetShowAside";
import { IDENTIFIER_CRYPTO_ASSET_EMBEDDED_LIST, IDENTIFIER_CRYPTO_ASSET_LIST } from "./functions";
import {
    CRYPTO_ASSET_TYPE_CHOICES,
    CRYPTO_COMPONENT_RELATION_PROVIDES,
    CRYPTO_COMPONENT_RELATION_USES,
    CRYPTO_MATERIAL_TYPE_CHOICES,
    CRYPTO_PRIMITIVE_CHOICES,
    NIST_QUANTUM_SECURITY_LEVEL_CHOICES,
} from "./types";

const ShowActions = () => {
    const crypto_asset = useRecordContext();
    let filter = null;
    let storeKey = null;

    if (localStorage.getItem(IDENTIFIER_CRYPTO_ASSET_LIST) === "true") {
        filter = {};
        storeKey = "crypto_assets.list";
    } else if (crypto_asset && localStorage.getItem(IDENTIFIER_CRYPTO_ASSET_EMBEDDED_LIST) === "true") {
        filter = { product: crypto_asset.product };
        storeKey = "crypto_assets.embedded";
    }

    return (
        <TopToolbar>
            {filter && storeKey && (
                <PrevNextButtons
                    filter={filter}
                    linkType="show"
                    sort={{ field: "name", order: "ASC" }}
                    storeKey={storeKey}
                />
            )}
        </TopToolbar>
    );
};

const CryptoAssetComponent = () => {
    const { classes } = useStyles();
    return (
        <WithRecord
            render={(crypto_asset) => (
                <Box sx={{ width: "100%" }}>
                    <Paper sx={{ marginBottom: 2, padding: 2 }}>
                        <Stack spacing={1}>
                            <Typography variant="h6" sx={{ alignItems: "center", display: "flex" }}>
                                <crypto_assets.icon />
                                &nbsp;&nbsp;Cryptographic Asset
                            </Typography>
                            <Stack direction="row" spacing={4}>
                                <Labeled>
                                    <TextField source="name" className={classes.fontBigBold} />
                                </Labeled>
                                <Labeled>
                                    <SelectField
                                        source="asset_type"
                                        label="Asset type"
                                        choices={CRYPTO_ASSET_TYPE_CHOICES}
                                        className={classes.fontBigBold}
                                    />
                                </Labeled>
                                {crypto_asset.material_type && (
                                    <Labeled>
                                        <SelectField
                                            source="material_type"
                                            label="Material type"
                                            choices={CRYPTO_MATERIAL_TYPE_CHOICES}
                                            className={classes.fontBigBold}
                                        />
                                    </Labeled>
                                )}
                            </Stack>
                            <Stack direction="row" spacing={4}>
                                {crypto_asset.algorithm && (
                                    <Labeled>
                                        <TextField source="algorithm" />
                                    </Labeled>
                                )}
                                {crypto_asset.primitive && (
                                    <Labeled>
                                        <SelectField source="primitive" choices={CRYPTO_PRIMITIVE_CHOICES} />
                                    </Labeled>
                                )}
                                {crypto_asset.algorithm_family && (
                                    <Labeled>
                                        <TextField source="algorithm_family" label="Algorithm family" />
                                    </Labeled>
                                )}
                                {typeof crypto_asset.nist_quantum_security_level === "number" && (
                                    <Labeled>
                                        <SelectField
                                            source="nist_quantum_security_level"
                                            label="Quantum level"
                                            choices={NIST_QUANTUM_SECURITY_LEVEL_CHOICES}
                                        />
                                    </Labeled>
                                )}
                                {typeof crypto_asset.key_size === "number" && (
                                    <Labeled>
                                        <NumberField source="key_size" label="Key size" />
                                    </Labeled>
                                )}
                                {crypto_asset.not_valid_after && (
                                    <Labeled>
                                        <DateField source="not_valid_after" label="Not valid after" showTime />
                                    </Labeled>
                                )}
                            </Stack>
                            {crypto_asset.locations && (
                                <Labeled>
                                    <TextField source="locations" sx={{ whiteSpace: "pre-line" }} />
                                </Labeled>
                            )}
                        </Stack>
                    </Paper>
                    {/* Keyed by the asset, so that paging starts again when moving to another asset */}
                    <CryptoAssetRelationList
                        key={`uses_${crypto_asset.id}`}
                        title="Uses"
                        filter={{ used_by: crypto_asset.id }}
                    />
                    <CryptoAssetRelationList
                        key={`used_by_${crypto_asset.id}`}
                        title="Used by"
                        filter={{ uses: crypto_asset.id }}
                        showUsedIn
                    />
                    <CryptoAssetComponentList
                        title="Provided by components"
                        componentRelations={crypto_asset.component_relations ?? []}
                        relationType={CRYPTO_COMPONENT_RELATION_PROVIDES}
                    />
                    <CryptoAssetComponentList
                        title="Used by components"
                        componentRelations={crypto_asset.component_relations ?? []}
                        relationType={CRYPTO_COMPONENT_RELATION_USES}
                    />
                    {crypto_asset.crypto_properties && (
                        <Paper sx={{ marginBottom: 1, padding: 2 }}>
                            <Typography variant="h6" sx={{ marginBottom: 1 }}>
                                Crypto properties
                            </Typography>
                            <JsonViewer
                                value={JSON.parse(crypto_asset.crypto_properties)}
                                groupArraysAfterLength={10000}
                                displayDataTypes={false}
                                displaySize={false}
                                indentWidth={4}
                                collapseStringsAfterLength={false}
                                enableClipboard={false}
                                className={classes.displayFontSize}
                                theme={getResolvedSettingTheme() as JsonViewerTheme}
                                sx={{ padding: 1 }}
                            />
                        </Paper>
                    )}
                </Box>
            )}
        />
    );
};

const CryptoAssetShow = () => {
    return (
        <Show actions={<ShowActions />} component={CryptoAssetComponent} aside={<CryptoAssetShowAside />}>
            <Fragment />
        </Show>
    );
};

export default CryptoAssetShow;
