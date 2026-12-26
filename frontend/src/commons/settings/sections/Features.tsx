import { Divider, Grid, Stack, Typography } from "@mui/material";
import {
    BooleanField,
    BooleanInput,
    FormDataConsumer,
    Labeled,
    NumberField,
    NumberInput,
    RadioButtonGroupInput,
    TextField,
    TextInput,
    useRecordContext,
} from "react-admin";

import {
    validate_0_1200,
    validate_0_999999,
    validate_255,
    validate_2048,
    validate_required_0_001_100,
    validate_required_1_99,
    validate_required_255,
} from "../../custom_validators";
import { TextInputWide } from "../../layout/themes";
import { VEX_JUSTIFICATION_TYPE_CHOICES } from "../../types";

/** The backend does not accept null for these fields, they have to be sent as an empty string. */
export const transformFeatures = (data: any) => {
    data.vulnerablecode_base_url ??= "";
    data.vulnerablecode_api_key ??= "";
    data.internal_components ??= "";
    data.scancodeio_base_url ??= "";
    data.scancodeio_api_key ??= "";
    data.scancodeio_webhook_base_url ??= "";
};

const FeatureGroup = ({ label, first = false }: { label: string; first?: boolean }) => (
    <>
        {!first && <Divider sx={{ width: "100%", marginTop: 2, marginBottom: 2 }} />}
        <Typography variant="subtitle1" sx={{ fontWeight: "bold", marginBottom: 2 }}>
            {label}
        </Typography>
    </>
);

export const FeaturesInputs = () => (
    <>
        <FeatureGroup label="General" first />
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2}>
                    <BooleanInput
                        source="feature_vex"
                        label="Enable VEX"
                        helperText="Export and import VEX documents in various formats"
                    />
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <FormDataConsumer>
                        {({ formData }) =>
                            formData.feature_vex && (
                                <RadioButtonGroupInput
                                    source="vex_justification_style"
                                    label="VEX justification style"
                                    choices={VEX_JUSTIFICATION_TYPE_CHOICES}
                                />
                            )
                        }
                    </FormDataConsumer>
                </Stack>
            </Grid>
        </Grid>
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2}>
                    <BooleanInput source="feature_license_management" label="Enable license management" />
                    <BooleanInput source="feature_crypto_assets" label="Enable crypto assets" />
                    <BooleanInput
                        source="observation_count_from_metrics"
                        label="Calculate observation count from metrics"
                    />
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <BooleanInput
                        source="feature_cross_scanner_deduplication"
                        label="Enable cross scanner deduplication"
                    />
                    <BooleanInput source="feature_show_product_header_chips" label="Show chips in Product header" />
                    <BooleanInput source="feature_email_invitations" label="Enable email invitations" />
                </Stack>
            </Grid>
        </Grid>

        <FeatureGroup label="Imports and scanning" />
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2}>
                    <BooleanInput source="feature_automatic_api_import" label="Enable automatic API imports" />
                </Stack>
            </Grid>
        </Grid>
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2}>
                    <BooleanInput source="feature_exploit_information" label="Enable exploit enrichment from cvss-bt" />
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <FormDataConsumer>
                        {({ formData }) =>
                            formData.feature_exploit_information && (
                                <NumberInput
                                    source="exploit_information_max_age_years"
                                    label="Maximum age of CVEs for enrichment in years"
                                    min={0}
                                    step={1}
                                    validate={validate_0_999999}
                                />
                            )
                        }
                    </FormDataConsumer>
                </Stack>
            </Grid>
        </Grid>
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2} sx={{ marginBottom: 3 }}>
                    <BooleanInput
                        source="feature_automatic_osv_scanning"
                        label="Enable automatic OSV scanning"
                        helperText={false}
                    />
                    <BooleanInput
                        source="feature_automatic_osv_delta_scanning"
                        label="Enable automatic OSV delta scanning"
                        helperText="Scan products with changed OSV vulnerabilities every hour"
                    />
                </Stack>
            </Grid>
        </Grid>
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2} sx={{ marginBottom: 3 }}>
                    <TextInput
                        fullWidth
                        source="internal_components"
                        label="Internal components"
                        helperText="Regular expressions for purls of components not sent to OSV and VulnerableCode, one per line"
                        multiline
                        validate={validate_2048}
                    />
                </Stack>
            </Grid>
        </Grid>
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2}>
                    <BooleanInput
                        source="feature_automatic_vulnerablecode_scanning"
                        label="Enable automatic VulnerableCode scanning"
                    />
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <Stack spacing={1}>
                        <TextInputWide
                            source="vulnerablecode_base_url"
                            label="VulnerableCode base URL"
                            validate={validate_255}
                        />
                        <TextInputWide
                            source="vulnerablecode_api_key"
                            label="VulnerableCode API key"
                            validate={validate_255}
                        />
                        <NumberInput
                            source="vulnerablecode_cache_ttl_hours"
                            label="VulnerableCode cache time to live (hours)"
                            min={0}
                            step={1}
                            validate={validate_0_999999}
                        />
                    </Stack>
                </Stack>
            </Grid>
        </Grid>
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2}>
                    <BooleanInput source="feature_scancodeio_integration" label="Enable ScanCode.io integration" />
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <FormDataConsumer>
                        {({ formData }) =>
                            formData.feature_scancodeio_integration && (
                                <Stack spacing={1}>
                                    <TextInputWide
                                        source="scancodeio_base_url"
                                        label="ScanCode.io base URL"
                                        validate={validate_required_255}
                                    />
                                    <TextInputWide
                                        source="scancodeio_api_key"
                                        label="ScanCode.io API key"
                                        validate={validate_required_255}
                                    />
                                    <TextInputWide
                                        source="scancodeio_webhook_base_url"
                                        label="SecObserve URL for ScanCode.io webhooks"
                                        helperText="Base URL of SecObserve as reached by ScanCode.io"
                                        validate={validate_required_255}
                                    />
                                </Stack>
                            )
                        }
                    </FormDataConsumer>
                </Stack>
            </Grid>
        </Grid>

        <FeatureGroup label="Rules and assessments" />
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2}>
                    <BooleanInput source="feature_general_rules_need_approval" label="General rules need approval" />
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <NumberInput
                        source="risk_acceptance_expiry_days"
                        label="Risk acceptance expiry (days)"
                        min={0}
                        step={1}
                        validate={validate_0_999999}
                        helperText="Days before risk acceptance expires, 0 means no expiry"
                        sx={{ marginBottom: 2 }}
                    />
                </Stack>
            </Grid>
        </Grid>
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2}>
                    <BooleanInput
                        source="feature_apply_rules_after_epss_import"
                        label="Apply rules again after the EPSS import"
                    />
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <FormDataConsumer>
                        {({ formData }) =>
                            formData.feature_apply_rules_after_epss_import && (
                                <NumberInput
                                    source="apply_rules_epss_step"
                                    label="EPSS step in percentage points"
                                    validate={validate_required_0_001_100}
                                />
                            )
                        }
                    </FormDataConsumer>
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <FormDataConsumer>
                        {({ formData }) =>
                            formData.feature_apply_rules_after_epss_import && (
                                <NumberInput
                                    source="rule_refresh_cycle_days"
                                    label="Rule refresh cycle (days)"
                                    min={0}
                                    step={1}
                                    validate={validate_0_999999}
                                    helperText="Every observation is refreshed at least once every N days, 0 switches the refresh cycle off"
                                />
                            )
                        }
                    </FormDataConsumer>
                </Stack>
            </Grid>
        </Grid>

        <FeatureGroup label="Audit trail" />
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2}>
                    <BooleanInput source="feature_audit_trail" label="Enable audit trail" />
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <NumberInput
                        source="audit_trail_retention_months"
                        label="Audit trail retention (months)"
                        min={0}
                        step={1}
                        validate={validate_0_1200}
                        helperText="Months before audit events are deleted, 0 means keep forever"
                    />
                </Stack>
            </Grid>
        </Grid>

        <FeatureGroup label="Uploaded files" />
        <Grid container spacing={2} sx={{ width: "100%" }}>
            <Grid size={4}>
                <Stack spacing={2}>
                    <BooleanInput
                        source="feature_uploaded_file_archive"
                        label="Enable archive of uploaded files"
                        helperText="Keep the original files of uploads, needs an object storage (S3_BUCKET)"
                    />
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <NumberInput
                        source="uploaded_file_retention_months"
                        label="Uploaded files retention (months)"
                        min={0}
                        step={1}
                        validate={validate_0_1200}
                        helperText="Months before uploaded files are deleted from the archive, 0 means keep forever"
                    />
                </Stack>
            </Grid>
            <Grid size={3}>
                <Stack spacing={2}>
                    <NumberInput
                        source="uploaded_file_local_copy_days"
                        label="Local copies of uploaded files (days)"
                        min={1}
                        step={1}
                        validate={validate_required_1_99}
                        helperText="Days an uploaded file is kept locally and its transfer is retried while the storage fails"
                    />
                </Stack>
            </Grid>
        </Grid>
    </>
);

export const FeaturesFields = () => {
    const settings: any = useRecordContext();
    if (!settings) {
        return null;
    }

    return (
        <>
            <FeatureGroup label="General" first />
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Enable VEX">
                            <BooleanField source="feature_vex" />
                        </Labeled>
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        {settings.feature_vex && (
                            <Labeled label="VEX justification style">
                                <TextField source="vex_justification_style" />
                            </Labeled>
                        )}
                    </Stack>
                </Grid>
            </Grid>
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Enable license management">
                            <BooleanField source="feature_license_management" />
                        </Labeled>
                        <Labeled label="Enable crypto assets">
                            <BooleanField source="feature_crypto_assets" />
                        </Labeled>
                        <Labeled label="Calculate observation count from metrics">
                            <BooleanField source="observation_count_from_metrics" />
                        </Labeled>
                        <Labeled label="Full text search activated">
                            <BooleanField source="feature_full_text_search" />
                        </Labeled>
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Enable cross scanner deduplication">
                            <BooleanField source="feature_cross_scanner_deduplication" />
                        </Labeled>
                        <Labeled label="Show chips in Product header">
                            <BooleanField source="feature_show_product_header_chips" />
                        </Labeled>
                        <Labeled label="Enable email invitations">
                            <BooleanField source="feature_email_invitations" />
                        </Labeled>
                    </Stack>
                </Grid>
            </Grid>

            <FeatureGroup label="Imports and scanning" />
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Enable automatic API imports">
                            <BooleanField source="feature_automatic_api_import" />
                        </Labeled>
                    </Stack>
                </Grid>
            </Grid>
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Enable exploit enrichment from cvss-bt">
                            <BooleanField source="feature_exploit_information" />
                        </Labeled>
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        {settings.feature_exploit_information && (
                            <Labeled label="Maximum age of CVEs for enrichment in years">
                                <NumberField source="exploit_information_max_age_years" />
                            </Labeled>
                        )}
                    </Stack>
                </Grid>
            </Grid>
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Enable automatic OSV scanning">
                            <BooleanField source="feature_automatic_osv_scanning" />
                        </Labeled>
                        <Labeled label="Enable automatic OSV delta scanning">
                            <BooleanField source="feature_automatic_osv_delta_scanning" />
                        </Labeled>
                    </Stack>
                </Grid>
            </Grid>
            {settings.internal_components && (
                <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                    <Grid size={6}>
                        <Labeled label="Internal components, not sent to OSV and VulnerableCode">
                            <TextField source="internal_components" sx={{ whiteSpace: "pre-line" }} />
                        </Labeled>
                    </Grid>
                </Grid>
            )}
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Enable automatic VulnerableCode scanning">
                            <BooleanField source="feature_automatic_vulnerablecode_scanning" />
                        </Labeled>
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Stack spacing={1}>
                            {settings.vulnerablecode_base_url && (
                                <Labeled label="VulnerableCode base URL">
                                    <TextField source="vulnerablecode_base_url" />
                                </Labeled>
                            )}
                            {settings.vulnerablecode_base_url && (
                                <Labeled label="VulnerableCode cache time to live (hours)">
                                    <NumberField source="vulnerablecode_cache_ttl_hours" />
                                </Labeled>
                            )}
                        </Stack>
                    </Stack>
                </Grid>
            </Grid>
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Enable ScanCode.io integration">
                            <BooleanField source="feature_scancodeio_integration" />
                        </Labeled>
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        {settings.feature_scancodeio_integration && (
                            <Stack spacing={1}>
                                {settings.scancodeio_base_url && (
                                    <Labeled label="ScanCode.io base URL">
                                        <TextField source="scancodeio_base_url" />
                                    </Labeled>
                                )}
                                {settings.scancodeio_webhook_base_url && (
                                    <Labeled label="SecObserve URL for ScanCode.io webhooks">
                                        <TextField source="scancodeio_webhook_base_url" />
                                    </Labeled>
                                )}
                            </Stack>
                        )}
                    </Stack>
                </Grid>
            </Grid>

            <FeatureGroup label="Rules and assessments" />
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="General rules need approval">
                            <BooleanField source="feature_general_rules_need_approval" />
                        </Labeled>
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Risk acceptance expiry (days)">
                            <NumberField source="risk_acceptance_expiry_days" />
                        </Labeled>
                    </Stack>
                </Grid>
            </Grid>
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Apply rules again after the EPSS import">
                            <BooleanField source="feature_apply_rules_after_epss_import" />
                        </Labeled>
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        {settings.feature_apply_rules_after_epss_import && (
                            <Labeled label="EPSS step in percentage points">
                                <NumberField source="apply_rules_epss_step" />
                            </Labeled>
                        )}
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        {settings.feature_apply_rules_after_epss_import && (
                            <Labeled label="Rule refresh cycle (days)">
                                <NumberField source="rule_refresh_cycle_days" />
                            </Labeled>
                        )}
                    </Stack>
                </Grid>
            </Grid>

            <FeatureGroup label="Audit trail" />
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Enable audit trail">
                            <BooleanField source="feature_audit_trail" />
                        </Labeled>
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Audit trail retention (months)">
                            <NumberField source="audit_trail_retention_months" />
                        </Labeled>
                    </Stack>
                </Grid>
            </Grid>

            <FeatureGroup label="Uploaded files" />
            <Grid container spacing={2} sx={{ width: "100%", marginBottom: 2 }}>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Enable archive of uploaded files">
                            <BooleanField source="feature_uploaded_file_archive" />
                        </Labeled>
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Uploaded files retention (months)">
                            <NumberField source="uploaded_file_retention_months" />
                        </Labeled>
                    </Stack>
                </Grid>
                <Grid size={3}>
                    <Stack spacing={2}>
                        <Labeled label="Local copies of uploaded files (days)">
                            <NumberField source="uploaded_file_local_copy_days" />
                        </Labeled>
                    </Stack>
                </Grid>
            </Grid>
        </>
    );
};
