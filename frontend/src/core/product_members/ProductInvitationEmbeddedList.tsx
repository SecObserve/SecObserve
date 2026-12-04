import { Chip } from "@mui/material";
import {
    Datagrid,
    DateField,
    FunctionField,
    ListContextProvider,
    ResourceContextProvider,
    SelectField,
    WithRecord,
    useListController,
    useNotify,
    useRefresh,
} from "react-admin";

import {
    PERMISSION_PRODUCT_MEMBER_CREATE,
    PERMISSION_PRODUCT_MEMBER_EDIT,
    ROLE_CHOICES,
} from "../../access_control/types";
import { getSettingListSize, getSettingRowsPerPage } from "../../access_control/users/functions";
import { CustomPagination } from "../../commons/custom_fields/CustomPagination";
import { httpClient } from "../../commons/ra-data-django-rest-framework";

const INVITATION_STATUS_PENDING = "Pending";

const getChipColor = (status: string): "default" | "primary" | "warning" => {
    if (status === INVITATION_STATUS_PENDING) {
        return "warning";
    }
    if (status === "Accepted") {
        return "primary";
    }
    return "default";
};

const ResendButton = ({ invitation }: { invitation: any }) => {
    const refresh = useRefresh();
    const notify = useNotify();

    const resend = () => {
        httpClient(window.__RUNTIME_CONFIG__.API_BASE_URL + "/product_invitations/" + invitation.id + "/resend/", {
            method: "PATCH",
            body: JSON.stringify({}),
        })
            .then(() => {
                refresh();
                notify("Invitation resent", { type: "success" });
            })
            .catch((error) => {
                notify(error.message, { type: "warning" });
            });
    };

    return (
        <Chip label="Resend" onClick={resend} size="small" variant="outlined" sx={{ marginRight: "8px" }} clickable />
    );
};

const RevokeButton = ({ invitation }: { invitation: any }) => {
    const refresh = useRefresh();
    const notify = useNotify();

    const revoke = () => {
        httpClient(window.__RUNTIME_CONFIG__.API_BASE_URL + "/product_invitations/" + invitation.id + "/revoke/", {
            method: "PATCH",
            body: JSON.stringify({}),
        })
            .then(() => {
                refresh();
                notify("Invitation revoked", { type: "success" });
            })
            .catch((error) => {
                notify(error.message, { type: "warning" });
            });
    };

    return <Chip label="Revoke" onClick={revoke} size="small" variant="outlined" clickable />;
};

type ProductInvitationEmbeddedListProps = {
    product: any;
};

const ProductInvitationEmbeddedList = ({ product }: ProductInvitationEmbeddedListProps) => {
    const listContext = useListController({
        filter: { product: Number(product.id) },
        perPage: getSettingRowsPerPage(),
        resource: "product_invitations",
        sort: { field: "created", order: "DESC" },
        disableSyncWithLocation: true,
    });

    if (listContext.isLoading) {
        return <div>Loading...</div>;
    }

    const mayManageInvitations =
        product?.permissions?.includes(PERMISSION_PRODUCT_MEMBER_EDIT) ||
        product?.permissions?.includes(PERMISSION_PRODUCT_MEMBER_CREATE);

    return (
        <ResourceContextProvider value="product_invitations">
            <ListContextProvider value={listContext}>
                <div style={{ width: "100%" }}>
                    <Datagrid
                        size={getSettingListSize()}
                        sx={{ width: "100%" }}
                        bulkActionButtons={false}
                        rowClick={false}
                        resource="product_invitations"
                    >
                        <FunctionField label="Email" render={(invitation: any) => invitation.email} />
                        <SelectField source="role" choices={ROLE_CHOICES} />
                        <DateField source="created" showTime />
                        <DateField source="expires_at" showTime />
                        <FunctionField
                            label="Status"
                            render={(invitation: any) => (
                                <Chip
                                    label={invitation.status}
                                    size="small"
                                    color={getChipColor(invitation.status)}
                                    variant="outlined"
                                />
                            )}
                        />
                        {mayManageInvitations && (
                            <WithRecord
                                render={(invitation: any) =>
                                    invitation.status === INVITATION_STATUS_PENDING && (
                                        <>
                                            <ResendButton invitation={invitation} />
                                            <RevokeButton invitation={invitation} />
                                        </>
                                    )
                                }
                            />
                        )}
                    </Datagrid>
                    <CustomPagination />
                </div>
            </ListContextProvider>
        </ResourceContextProvider>
    );
};

export default ProductInvitationEmbeddedList;
