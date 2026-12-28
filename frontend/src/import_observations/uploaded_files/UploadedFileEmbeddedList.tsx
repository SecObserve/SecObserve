import DownloadIcon from "@mui/icons-material/Download";
import { Alert, Button, Stack, Typography } from "@mui/material";
import { MouseEvent, useState } from "react";
import {
    Datagrid,
    FilterForm,
    Labeled,
    ListContextProvider,
    NumberField,
    ResourceContextProvider,
    TextField,
    TextInput,
    WithRecord,
    useListController,
    useNotify,
    useRecordContext,
} from "react-admin";

import { fetch_get } from "../../access_control/auth_provider/fetch_instance";
import { getSettingListSize, getSettingRowsPerPage } from "../../access_control/users/functions";
import CopyToClipboardButton from "../../commons/custom_fields/CopyToClipboardButton";
import { CustomPagination } from "../../commons/custom_fields/CustomPagination";
import { DateField } from "../../commons/custom_fields/DateField";
import { DateRangeFilter } from "../../commons/custom_fields/DateRangeFilter";
import { UploadedFile } from "../types";

const DownloadButton = () => {
    const uploadedFile = useRecordContext<UploadedFile>();
    const notify = useNotify();
    const [downloading, setDownloading] = useState(false);

    if (uploadedFile?.storage_state !== "Stored") {
        return null;
    }

    const download = (event: MouseEvent) => {
        // The button is in a clickable row of the list
        event.stopPropagation();
        setDownloading(true);
        fetch_get(`/uploaded_files/${uploadedFile.id}/download/`)
            .then(async (response: Response) => {
                const url = window.URL.createObjectURL(await response.blob());
                const link = document.createElement("a");
                link.href = url;
                link.download = uploadedFile.filename;
                link.click();
                window.URL.revokeObjectURL(url);
                notify("File downloaded", { type: "success" });
            })
            .catch((error: Error) => notify(error.message, { type: "warning" }))
            .finally(() => setDownloading(false));
    };

    return (
        <Button
            size="small"
            startIcon={<DownloadIcon />}
            onClick={download}
            loading={downloading}
            loadingPosition="start"
        >
            Download
        </Button>
    );
};

const STORAGE_MESSAGES = {
    Pending: { severity: "info", text: "The file is being transferred to the storage." },
    Local: {
        severity: "warning",
        text: "The file is not in the storage yet. A local copy is kept and the transfer is retried automatically.",
    },
    Failed: {
        severity: "error",
        text: "The import was successful, but the file could not be stored and is not available for download.",
    },
} as const;

const UploadedFileExpand = () => (
    <WithRecord
        render={(uploadedFile: UploadedFile) => (
            <Stack spacing={2} sx={{ paddingY: 1 }}>
                {uploadedFile.storage_state !== "Stored" && (
                    <Alert severity={STORAGE_MESSAGES[uploadedFile.storage_state].severity}>
                        {STORAGE_MESSAGES[uploadedFile.storage_state].text}
                        {uploadedFile.storage_error && (
                            <Typography
                                variant="caption"
                                component="div"
                                sx={{ marginTop: 0.5, fontFamily: "monospace", overflowWrap: "anywhere" }}
                            >
                                {uploadedFile.storage_error}
                            </Typography>
                        )}
                    </Alert>
                )}
                <Labeled label="SHA-256">
                    <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
                        <Typography variant="body2" sx={{ fontFamily: "monospace", overflowWrap: "anywhere" }}>
                            {uploadedFile.sha256}
                        </Typography>
                        <CopyToClipboardButton
                            text={uploadedFile.sha256}
                            message="SHA-256 copied to clipboard"
                            variant="text"
                            size="small"
                        />
                    </Stack>
                </Labeled>
            </Stack>
        )}
    />
);

type UploadedFileEmbeddedListProps = {
    product: any;
};

const UploadedFileEmbeddedList = ({ product }: UploadedFileEmbeddedListProps) => {
    function listFilters(product: any) {
        const filters = [<DateRangeFilter key="created" fields={[{ source: "created", label: "Created" }]} alwaysOn />];
        if (product?.has_branches) {
            filters.push(<TextInput key="branch_name" source="branch_name" label="Branch / Version" alwaysOn />);
        }
        if (product?.has_services) {
            filters.push(<TextInput key="service_name" source="service_name" label="Service" alwaysOn />);
        }
        filters.push(<TextInput key="filename" source="filename" alwaysOn />);
        filters.push(<TextInput key="scanner" source="scanner" alwaysOn />);
        return filters;
    }

    const listContext = useListController({
        filter: { product: Number(product.id) },
        perPage: getSettingRowsPerPage(),
        resource: "uploaded_files",
        sort: { field: "created", order: "DESC" },
        disableSyncWithLocation: true,
        storeKey: "uploaded_files.embedded",
    });

    if (listContext.isLoading) {
        return <div>Loading...</div>;
    }

    return (
        <ResourceContextProvider value="uploaded_files">
            <ListContextProvider value={listContext}>
                <div style={{ width: "100%" }}>
                    <FilterForm filters={listFilters(product)} />
                    <Datagrid
                        size={getSettingListSize()}
                        sx={{ width: "100%" }}
                        bulkActionButtons={false}
                        rowClick="expand"
                        expand={<UploadedFileExpand />}
                        expandSingle
                    >
                        <DateField source="created" showTime />
                        {product?.has_branches && <TextField source="branch_name" label="Branch / Version" />}
                        {product?.has_services && <TextField source="service_name" label="Service" />}
                        <TextField source="filename" />
                        <TextField source="scanner" />
                        <NumberField source="size" label="Size (bytes)" />
                        <TextField source="user_full_name" label="User" />
                        <TextField source="storage_state" label="Storage" />
                        <DownloadButton />
                    </Datagrid>
                    <CustomPagination />
                </div>
            </ListContextProvider>
        </ResourceContextProvider>
    );
};

export default UploadedFileEmbeddedList;
