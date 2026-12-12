import { Alert, Dialog, DialogContent, DialogTitle } from "@mui/material";
import { Fragment, useState } from "react";
import { SaveButton, SimpleForm, useCreate, useNotify, useRefresh } from "react-admin";
import { useFormContext } from "react-hook-form";

import { ROLE_CHOICES } from "../../access_control/types";
import AddButton from "../../commons/custom_fields/AddButton";
import CancelButton from "../../commons/custom_fields/CancelButton";
import Toolbar from "../../commons/custom_fields/Toolbar";
import { validate_255, validate_required } from "../../commons/custom_validators";
import { AutocompleteInputWide, TextInputWide } from "../../commons/layout/themes";

export type ProductInvitationAddProps = {
    id: any;
};

const ProductInvitationAdd = ({ id }: ProductInvitationAddProps) => {
    const [open, setOpen] = useState(false);
    const refresh = useRefresh();
    const notify = useNotify();
    const [create, { isPending }] = useCreate();
    const handleOpen = () => setOpen(true);
    const handleCancel = () => {
        resetState();
        setOpen(false);
    };
    const handleClose = (event: object, reason: string) => {
        if (reason && reason == "backdropClick") return;
        resetState();
        setOpen(false);
    };

    const [email_address, setEmail] = useState("");
    const [role, setRole] = useState<number | undefined>(undefined);
    const resetState = () => {
        setEmail("");
        setRole(undefined);
    };

    const CustomToolbar = () => {
        const { reset } = useFormContext();

        const invite = (close_dialog: boolean) => {
            create(
                "product_invitations",
                { data: { product: id, email: email_address, role: role } },
                {
                    onSuccess: () => {
                        refresh();
                        notify("Invitation sent", { type: "success" });
                        resetState();
                        reset();
                        if (close_dialog) {
                            setOpen(false);
                        }
                    },
                    onError: (error: any) => {
                        notify(error.message, { type: "warning" });
                    },
                }
            );
        };

        const handleSaveContinue = (e: any) => {
            e.preventDefault(); // necessary to prevent default SaveButton submit logic
            invite(false);
        };

        const handleSaveClose = (e: any) => {
            e.preventDefault(); // necessary to prevent default SaveButton submit logic
            invite(true);
        };

        return (
            <Toolbar>
                <CancelButton onClick={handleCancel} />
                <SaveButton disabled={isPending} label="Save & Continue" type="button" onClick={handleSaveContinue} />
                <SaveButton disabled={isPending} type="button" onClick={handleSaveClose} />
            </Toolbar>
        );
    };

    return (
        <Fragment>
            <AddButton title="Invite user member" onClick={handleOpen} />
            <Dialog open={open} onClose={handleClose}>
                <DialogTitle>Invite user member</DialogTitle>
                <DialogContent>
                    {window.__RUNTIME_CONFIG__.OIDC_ENABLE != "true" && (
                        <Alert severity="info">
                            OpenID Connect is not enabled. An administrator has to create a user account with this email
                            address before the invited user becomes a member.
                        </Alert>
                    )}
                    <SimpleForm toolbar={<CustomToolbar />}>
                        <TextInputWide
                            source="email"
                            label="Email address"
                            validate={[...validate_required, ...validate_255]}
                            onChange={(e) => setEmail(e.target.value)}
                        />
                        <AutocompleteInputWide
                            source="role"
                            choices={ROLE_CHOICES}
                            validate={validate_required}
                            onChange={(e) => setRole(e)}
                        />
                    </SimpleForm>
                </DialogContent>
            </Dialog>
        </Fragment>
    );
};

export default ProductInvitationAdd;
