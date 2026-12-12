import { useState } from "react";
import { Confirm, useDelete, useNotify, useRefresh } from "react-admin";

import RemoveButton from "../../commons/custom_fields/RemoveButton";

type InstancePermissionDeleteProps = {
    instance_permission: any;
};

const InstancePermissionDelete = ({ instance_permission }: InstancePermissionDeleteProps) => {
    const [open, setOpen] = useState(false);
    const [deleteOne, { isPending }] = useDelete();
    const refresh = useRefresh();
    const notify = useNotify();

    const handleConfirm = async () => {
        deleteOne(
            "instance_permissions",
            { id: instance_permission.id },
            {
                onSuccess: () => {
                    setOpen(false);
                    refresh();
                    notify("Instance permission removed", { type: "success" });
                },
                onError: (error: any) => {
                    notify("Instance permission could not be removed: " + error.message, { type: "warning" });
                },
            }
        );
    };

    return (
        <>
            <RemoveButton title="Remove" onClick={() => setOpen(true)} />
            <Confirm
                loading={isPending}
                isOpen={open}
                title="Remove instance permission"
                content="Are you sure you want to remove this instance permission?"
                onConfirm={handleConfirm}
                onClose={() => setOpen(false)}
            />
        </>
    );
};

export default InstancePermissionDelete;
