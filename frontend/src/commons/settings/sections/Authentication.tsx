import { Grid } from "@mui/material";
import {
    BooleanField,
    BooleanInput,
    Labeled,
    NumberField,
    NumberInput,
    TextField,
    TextInput,
    useRecordContext,
} from "react-admin";

import { validate_0_999999, validate_255, validate_1024 } from "../../custom_validators";

const OIDC_LOGIN_RESTRICTION_HELPER_TEXT =
    "Comma separated list of OIDC group names allowed to log in. " +
    "Members of at least one of these groups may log in. Empty means no restriction.";
const OIDC_LOGIN_RESTRICTION_LOCKED_HELPER_TEXT = "Managed by environment variable";

/** The backend does not accept null for these fields, they have to be sent as an empty string. */
export const transformAuthentication = (data: any) => {
    data.internal_users ??= "";
    // The backend rejects the field while the environment variable manages it
    if (data.oidc_login_restriction_groups_locked) {
        delete data.oidc_login_restriction_groups;
    } else {
        data.oidc_login_restriction_groups ??= "";
    }
};

/** The input is disabled while the environment variable manages the setting. */
const OidcLoginRestrictionGroupsInput = () => {
    const settings: any = useRecordContext();
    const locked: boolean = settings?.oidc_login_restriction_groups_locked ?? false;

    return (
        <TextInput
            fullWidth
            source="oidc_login_restriction_groups"
            label="OIDC login restriction groups"
            validate={validate_1024}
            helperText={locked ? OIDC_LOGIN_RESTRICTION_LOCKED_HELPER_TEXT : OIDC_LOGIN_RESTRICTION_HELPER_TEXT}
            disabled={locked}
            sx={{ marginBottom: 2 }}
        />
    );
};

export const AuthenticationInputs = () => (
    <>
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <NumberInput
                    autoFocus
                    source="jwt_validity_duration_user"
                    label="JWT validity duration user (hours)"
                    min={0}
                    step={1}
                    validate={validate_0_999999}
                    helperText="Validity duration of JWT tokens for regular users in hours"
                    sx={{ marginBottom: 2 }}
                />
            </Grid>
            <Grid size={4}>
                <NumberInput
                    source="jwt_validity_duration_superuser"
                    label="JWT validity duration superuser (hours)"
                    min={0}
                    step={1}
                    validate={validate_0_999999}
                    helperText="Validity duration of JWT tokens for superusers in hours"
                    sx={{ marginBottom: 2 }}
                />
            </Grid>
        </Grid>
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={6}>
                <TextInput
                    fullWidth
                    source="internal_users"
                    label="Internal users"
                    validate={validate_255}
                    helperText="Comma separated list of email regular expressions to identify internal users"
                    sx={{ marginBottom: 2 }}
                />
            </Grid>
            <Grid size={6}>
                <OidcLoginRestrictionGroupsInput />
            </Grid>
        </Grid>
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <BooleanInput
                    source="oidc_strict_audience"
                    label="OIDC strict audience"
                    helperText="Require the audience claim to be a single string matching the client id. Disable if the OIDC provider issues a list of audiences."
                    sx={{ marginBottom: 2 }}
                />
            </Grid>
            <Grid size={4}>
                <NumberInput
                    source="oidc_clock_skew"
                    label="OIDC clock skew (seconds)"
                    min={0}
                    step={1}
                    validate={validate_0_999999}
                    helperText="Time margin in seconds for checks of issued at, not before and expiration of OIDC tokens"
                    sx={{ marginBottom: 2 }}
                />
            </Grid>
            <Grid size={4}>
                <NumberInput
                    source="oidc_api_token_max_authentication_age"
                    label="OIDC API token max authentication age (minutes)"
                    min={0}
                    step={1}
                    validate={validate_0_999999}
                    helperText="Maximum age of the OIDC authentication to create or revoke a user API token, 0 disables the check"
                    sx={{ marginBottom: 2 }}
                />
            </Grid>
        </Grid>
    </>
);

export const AuthenticationFields = () => {
    const settings: any = useRecordContext();
    if (!settings) {
        return null;
    }

    return (
        <>
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={4}>
                    <Labeled label="JWT validity duration user (hours)">
                        <NumberField source="jwt_validity_duration_user" />
                    </Labeled>
                </Grid>
                <Grid size={4}>
                    <Labeled label="JWT validity duration superuser (hours)">
                        <NumberField source="jwt_validity_duration_superuser" />
                    </Labeled>
                </Grid>
            </Grid>
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={4}>
                    {settings.internal_users && (
                        <Labeled label="Internal users">
                            <TextField source="internal_users" />
                        </Labeled>
                    )}
                </Grid>
                <Grid size={4}>
                    <Labeled label="OIDC strict audience">
                        <BooleanField source="oidc_strict_audience" />
                    </Labeled>
                </Grid>
            </Grid>
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={4}>
                    {settings.oidc_login_restriction_groups && (
                        <Labeled label="OIDC login restriction groups">
                            <TextField source="oidc_login_restriction_groups" />
                        </Labeled>
                    )}
                </Grid>
                <Grid size={4}>
                    {settings.oidc_login_restriction_groups_locked && (
                        <Labeled label="OIDC login restriction is managed by the environment variable">
                            <BooleanField source="oidc_login_restriction_groups_locked" />
                        </Labeled>
                    )}
                </Grid>
            </Grid>
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={4}>
                    <Labeled label="OIDC clock skew (seconds)">
                        <NumberField source="oidc_clock_skew" />
                    </Labeled>
                </Grid>
                <Grid size={4}>
                    <Labeled label="OIDC API token max authentication age (minutes)">
                        <NumberField source="oidc_api_token_max_authentication_age" />
                    </Labeled>
                </Grid>
            </Grid>
        </>
    );
};
