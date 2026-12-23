import { Paper, Stack, ToggleButton, ToggleButtonGroup, Typography } from "@mui/material";
import { useState } from "react";
import { ReferenceField, TextField } from "react-admin";

import { PERMISSION_PRODUCT_EDIT } from "../../access_control/types";
import LicenseComponentEmbeddedList from "../../licenses/license_components/LicenseComponentEmbeddedList";
import LicenseComponentOverview from "../../licenses/license_components/LicenseComponentOverview";
import LicensePolicyApply from "../../licenses/license_policies/LicensePolicyApply";
import { getElevation } from "../../metrics/functions";
import DependencyTreeButton from "./DependencyTreeButton";

type ProductShowLicenseComponentsProps = {
    product: any;
};

const ProductShowLicenseComponents = ({ product }: ProductShowLicenseComponentsProps) => {
    const [licenseView, setLicenseView] = useState(localStorage.getItem("license_view") ?? "detail");

    const handleLicenseViewChange = (value: string | null) => {
        // The value is null when the selected button is clicked again
        if (value) {
            localStorage.setItem("license_view", value);
            setLicenseView(value);
        }
    };

    const isInheritedPolicy = !product.license_policy && Boolean(product.product_group_license_policy);

    return (
        <>
            <Paper
                elevation={getElevation(false)}
                sx={{
                    alignItems: "center",
                    display: "grid",
                    // Equal outer columns keep the button in the middle, regardless of the length of the policy name
                    gridTemplateColumns: "1fr auto 1fr",
                    gap: 2,
                    padding: 2,
                    marginBottom: 2,
                }}
            >
                <ToggleButtonGroup
                    value={licenseView}
                    exclusive
                    size="small"
                    aria-label="List view"
                    onChange={(_, value) => handleLicenseViewChange(value)}
                >
                    <ToggleButton value="detail">Detail</ToggleButton>
                    <ToggleButton value="overview">Overview</ToggleButton>
                </ToggleButtonGroup>
                <DependencyTreeButton product={product} />
                <Stack direction="row" spacing={1} sx={{ alignItems: "center", justifyContent: "flex-end" }}>
                    <Typography variant="body2" color="textSecondary">
                        {isInheritedPolicy ? "License policy (product group):" : "License policy:"}
                    </Typography>
                    <ReferenceField
                        source={isInheritedPolicy ? "product_group_license_policy" : "license_policy"}
                        reference="license_policies"
                        link="show"
                        empty="None"
                        sx={{ "& a": { textDecoration: "none" } }}
                    >
                        <TextField source="name" />
                    </ReferenceField>
                    {product.permissions?.includes(PERMISSION_PRODUCT_EDIT) && <LicensePolicyApply product={product} />}
                </Stack>
            </Paper>
            {licenseView === "detail" && <LicenseComponentEmbeddedList product={product} />}
            {licenseView === "overview" && <LicenseComponentOverview product={product} />}
        </>
    );
};

export default ProductShowLicenseComponents;
