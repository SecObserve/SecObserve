import { Dialog, DialogContent, DialogTitle } from "@mui/material";
import { Fragment, useState } from "react";
import { FormDataConsumer, SimpleForm, useCreate, useNotify, useRefresh } from "react-admin";

import AddButton from "../../commons/custom_fields/AddButton";
import { ToolbarCancelSave } from "../../commons/custom_fields/ToolbarCancelSave";
import { validate_required } from "../../commons/custom_validators";
import { AutocompleteInputWide } from "../../commons/layout/themes";
import { INSTANCE_PERMISSION_AREA_CHOICES, getInstancePermissionRoleChoices } from "../types";

type InstancePermissionAddProps =
    { user: any; authorization_group?: never } | { user?: never; authorization_group: any };

const InstancePermissionAdd = ({ user, authorization_group }: InstancePermissionAddProps) => {
    const [open, setOpen] = useState(false);
    const [create, { isPending }] = useCreate();
    const refresh = useRefresh();
    const notify = useNotify();
    const handleOpen = () => setOpen(true);
    const handleCancel = () => setOpen(false);
    const handleClose = (event: object, reason: string) => {
        if (reason && reason == "backdropClick") return;
        setOpen(false);
    };

    const instance_permission_create = async (data: any) => {
        create(
            "instance_permissions",
            {
                data: {
                    user: user?.id,
                    authorization_group: authorization_group?.id,
                    area: data.area,
                    role: data.role,
                },
            },
            {
                onSuccess: () => {
                    setOpen(false);
                    refresh();
                    notify("Instance permission added", { type: "success" });
                },
                onError: (error: any) => {
                    notify(error.message, { type: "warning" });
                },
            }
        );
    };

    return (
        <Fragment>
            <AddButton title="Add instance permission" onClick={handleOpen} />
            <Dialog open={open} onClose={handleClose}>
                <DialogTitle>Add instance permission</DialogTitle>
                <DialogContent>
                    <SimpleForm
                        record={{}}
                        onSubmit={instance_permission_create}
                        toolbar={<ToolbarCancelSave disabled={isPending} onClick={handleCancel} />}
                    >
                        <AutocompleteInputWide
                            source="area"
                            choices={INSTANCE_PERMISSION_AREA_CHOICES}
                            validate={validate_required}
                        />
                        <FormDataConsumer>
                            {({ formData }) => (
                                <AutocompleteInputWide
                                    source="role"
                                    choices={getInstancePermissionRoleChoices(formData.area)}
                                    validate={validate_required}
                                />
                            )}
                        </FormDataConsumer>
                    </SimpleForm>
                </DialogContent>
            </Dialog>
        </Fragment>
    );
};

export default InstancePermissionAdd;
