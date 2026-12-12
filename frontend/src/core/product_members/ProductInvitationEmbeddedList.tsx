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

type InvitationActionButtonProps = {
    invitation: any;
    action: "resend" | "revoke";
    label: string;
    message: string;
};

const InvitationActionButton = ({ invitation, action, label, message }: InvitationActionButtonProps) => {
    const refresh = useRefresh();
    const notify = useNotify();

    const runAction = () => {
        httpClient(`${window.__RUNTIME_CONFIG__.API_BASE_URL}/product_invitations/${invitation.id}/${action}/`, {
            method: "PATCH",
            body: JSON.stringify({}),
        })
            .then(() => {
                refresh();
                notify(message, { type: "success" });
            })
            .catch((error) => {
                notify(error.message, { type: "warning" });
            });
    };

    return (
        <Chip label={label} onClick={runAction} size="small" variant="outlined" sx={{ marginRight: "8px" }} clickable />
    );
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
                                            <InvitationActionButton
                                                invitation={invitation}
                                                action="resend"
                                                label="Resend"
                                                message="Invitation resent"
                                            />
                                            <InvitationActionButton
                                                invitation={invitation}
                                                action="revoke"
                                                label="Revoke"
                                                message="Invitation revoked"
                                            />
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
