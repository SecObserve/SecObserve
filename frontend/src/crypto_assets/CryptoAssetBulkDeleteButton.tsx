import { useState } from "react";
import { Confirm, useListContext, useNotify, useRefresh, useUnselectAll } from "react-admin";

import RemoveButton from "../commons/custom_fields/RemoveButton";
import { Spinner } from "../commons/custom_fields/Spinner";
import { httpClient } from "../commons/ra-data-django-rest-framework";

type CryptoAssetBulkDeleteButtonProps = {
    product: any;
};

const CryptoAssetBulkDeleteButton = (props: CryptoAssetBulkDeleteButtonProps) => {
    const [open, setOpen] = useState(false);
    const { selectedIds } = useListContext();
    const refresh = useRefresh();
    const [loading, setLoading] = useState(false);
    const notify = useNotify();
    const unselectAll = useUnselectAll("crypto_assets", "crypto_assets.embedded");
    const handleClick = () => setOpen(true);
    const handleDialogClose = () => setOpen(false);

    const handleConfirm = async () => {
        setLoading(true);
        const url =
            window.__RUNTIME_CONFIG__.API_BASE_URL + "/products/" + props.product.id + "/crypto_assets_bulk_delete/";
        const delete_data = {
            crypto_assets: selectedIds,
        };

        httpClient(url, {
            method: "POST",
            body: JSON.stringify(delete_data),
        })
            .then(() => {
                refresh();
                setOpen(false);
                setLoading(false);
                unselectAll();
                notify("Crypto assets deleted", {
                    type: "success",
                });
            })
            .catch((error) => {
                refresh();
                setLoading(false);
                notify(error.message, {
                    type: "warning",
                });
            });
    };

    return (
        <>
            <RemoveButton title="Delete" onClick={handleClick} />
            <Confirm
                isOpen={open && !loading}
                title="Delete Crypto Assets"
                content="Are you sure you want to delete the selected crypto assets?"
                onConfirm={handleConfirm}
                onClose={handleDialogClose}
            />
            <Spinner open={open && loading} />
        </>
    );
};

export default CryptoAssetBulkDeleteButton;
