import { Box, Paper, Stack, Typography } from "@mui/material";
import { Labeled, TextField, WithRecord } from "react-admin";

import { DateField } from "../commons/custom_fields/DateField";
import { ProductReferenceField } from "../commons/custom_fields/ProductReferenceField";

const CryptoAssetShowAside = () => {
    return (
        <Box sx={{ width: "33%", marginLeft: 2 }}>
            <WithRecord
                render={(crypto_asset) => (
                    <Paper sx={{ marginBottom: 2, padding: 2 }}>
                        <Typography variant="h6" sx={{ marginBottom: 1 }}>
                            Metadata
                        </Typography>
                        <Stack spacing={1}>
                            <Labeled label="Product">
                                <ProductReferenceField
                                    link={(record: any, reference: any) =>
                                        `/${reference}/${record.id}/show/crypto_assets`
                                    }
                                />
                            </Labeled>
                            {crypto_asset.branch_name && (
                                <Labeled label="Branch">
                                    <TextField source="branch_name" />
                                </Labeled>
                            )}
                            {crypto_asset.origin_service_name && (
                                <Labeled label="Service">
                                    <TextField source="origin_service_name" />
                                </Labeled>
                            )}
                            {crypto_asset.upload_filename && (
                                <Labeled label="Upload filename">
                                    <TextField source="upload_filename" />
                                </Labeled>
                            )}
                            <Labeled label="Last change">
                                <DateField source="last_change" showTime />
                            </Labeled>
                            <Labeled label="Last seen">
                                <DateField source="import_last_seen" showTime />
                            </Labeled>
                            <Labeled label="Created">
                                <DateField source="created" showTime />
                            </Labeled>
                        </Stack>
                    </Paper>
                )}
            />
        </Box>
    );
};

export default CryptoAssetShowAside;
