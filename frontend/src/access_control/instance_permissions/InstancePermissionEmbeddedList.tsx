import { Stack } from "@mui/material";
import {
    Datagrid,
    ListContextProvider,
    ResourceContextProvider,
    SelectField,
    WithRecord,
    useListController,
} from "react-admin";

import { CustomPagination } from "../../commons/custom_fields/CustomPagination";
import { is_superuser } from "../../commons/functions";
import {
    INSTANCE_PERMISSION_AREA_CHOICES,
    INSTANCE_PERMISSION_ROLE_CHOICES,
    getInstancePermissionRoleChoices,
} from "../types";
import { getSettingListSize, getSettingRowsPerPage } from "../users/functions";
import InstancePermissionDelete from "./InstancePermissionDelete";
import InstancePermissionEdit from "./InstancePermissionEdit";

type InstancePermissionEmbeddedListProps =
    { user: any; authorization_group?: never } | { user?: never; authorization_group: any };

const InstancePermissionEmbeddedList = ({ user, authorization_group }: InstancePermissionEmbeddedListProps) => {
    const listContext = useListController({
        filter: user ? { user: Number(user.id) } : { authorization_group: Number(authorization_group.id) },
        perPage: getSettingRowsPerPage(),
        resource: "instance_permissions",
        sort: { field: "area", order: "ASC" },
        disableSyncWithLocation: true,
    });

    if (listContext.isLoading) {
        return <div>Loading...</div>;
    }

    return (
        <ResourceContextProvider value="instance_permissions">
            <ListContextProvider value={listContext}>
                <div style={{ width: "100%" }}>
                    <Datagrid
                        size={getSettingListSize()}
                        sx={{ width: "100%" }}
                        bulkActionButtons={false}
                        rowClick={false}
                        resource="instance_permissions"
                    >
                        <SelectField source="area" choices={INSTANCE_PERMISSION_AREA_CHOICES} />
                        <SelectField source="role" choices={INSTANCE_PERMISSION_ROLE_CHOICES} />
                        {is_superuser() && (
                            <WithRecord
                                render={(instance_permission) => (
                                    <Stack direction="row" spacing={4}>
                                        {getInstancePermissionRoleChoices(instance_permission.area).length > 1 && (
                                            <InstancePermissionEdit />
                                        )}
                                        <InstancePermissionDelete instance_permission={instance_permission} />
                                    </Stack>
                                )}
                            />
                        )}
                    </Datagrid>
                    <CustomPagination />
                </div>
            </ListContextProvider>
        </ResourceContextProvider>
    );
};

export default InstancePermissionEmbeddedList;
