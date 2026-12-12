import { Dialog, DialogContent, DialogTitle } from "@mui/material";
import { Fragment, useState } from "react";
import { FormDataConsumer, SimpleForm, useNotify, useRefresh, useUpdate } from "react-admin";

import EditButton from "../../commons/custom_fields/EditButton";
import { ToolbarCancelSave } from "../../commons/custom_fields/ToolbarCancelSave";
import { validate_required } from "../../commons/custom_validators";
import { AutocompleteInputWide } from "../../commons/layout/themes";
import { INSTANCE_PERMISSION_AREA_CHOICES, getInstancePermissionRoleChoices } from "../types";

const InstancePermissionEdit = () => {
    const [open, setOpen] = useState(false);
    const [update, { isPending }] = useUpdate();
    const refresh = useRefresh();
    const notify = useNotify();
    const handleOpen = () => setOpen(true);
    const handleCancel = () => setOpen(false);
    const handleClose = (event: object, reason: string) => {
        if (reason && reason == "backdropClick") return;
        setOpen(false);
    };

    const instance_permission_update = async (data: any) => {
        update(
            "instance_permissions",
            { id: data.id, data: { role: data.role } },
            {
                onSuccess: () => {
                    setOpen(false);
                    refresh();
                    notify("Instance permission updated", { type: "success" });
                },
                onError: (error: any) => {
                    notify(error.message, { type: "warning" });
                },
            }
        );
    };

    return (
        <Fragment>
            <EditButton title="Edit" onClick={handleOpen} />
            <Dialog open={open} onClose={handleClose}>
                <DialogTitle>Edit instance permission</DialogTitle>
                <DialogContent>
                    <SimpleForm
                        onSubmit={instance_permission_update}
                        toolbar={<ToolbarCancelSave disabled={isPending} onClick={handleCancel} />}
                    >
                        <AutocompleteInputWide source="area" choices={INSTANCE_PERMISSION_AREA_CHOICES} disabled />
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

export default InstancePermissionEdit;
