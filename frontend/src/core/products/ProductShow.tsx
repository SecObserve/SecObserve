import AccountTreeIcon from "@mui/icons-material/AccountTree";
import BarChartIcon from "@mui/icons-material/BarChart";
import ChecklistIcon from "@mui/icons-material/Checklist";
import UploadIcon from "@mui/icons-material/CloudUpload";
import ConstructionIcon from "@mui/icons-material/Construction";
import DocumentScannerIcon from "@mui/icons-material/DocumentScanner";
import FactCheckIcon from "@mui/icons-material/FactCheck";
import PeopleAltIcon from "@mui/icons-material/PeopleAlt";
import SettingsIcon from "@mui/icons-material/Settings";
import TokenIcon from "@mui/icons-material/Token";
import WebhookIcon from "@mui/icons-material/Webhook";
import { Badge, Divider, Stack, Typography } from "@mui/material";
import { Fragment } from "react";
import {
    EditButton,
    PrevNextButtons,
    Show,
    Tab,
    TabbedShowLayout,
    TopToolbar,
    WithRecord,
    useRecordContext,
} from "react-admin";
import { useParams } from "react-router";

import ApiTokenCreate from "../../access_control/api_tokens/ApiTokenCreate";
import ApiTokenEmbeddedList from "../../access_control/api_tokens/ApiTokenEmbeddedList";
import {
    PERMISSION_API_CONFIGURATION_CREATE,
    PERMISSION_BRANCH_CREATE,
    PERMISSION_OBSERVATION_CREATE,
    PERMISSION_PRODUCT_API_TOKEN_CREATE,
    PERMISSION_PRODUCT_AUDIT_TRAIL_VIEW,
    PERMISSION_PRODUCT_AUTHORIZATION_GROUP_MEMBER_CREATE,
    PERMISSION_PRODUCT_EDIT,
    PERMISSION_PRODUCT_IMPORT_OBSERVATIONS,
    PERMISSION_PRODUCT_MEMBER_CREATE,
    PERMISSION_PRODUCT_RULE_APPLY,
    PERMISSION_PRODUCT_RULE_CREATE,
    PERMISSION_SERVICE_CREATE,
    PERMISSION_WEBHOOK_CREATE,
} from "../../access_control/types";
import audit_trail from "../../audit_trail";
import ProductAuditEventEmbeddedList from "../../audit_trail/ProductAuditEventEmbeddedList";
import {
    feature_audit_trail,
    feature_crypto_assets,
    feature_email_invitations,
    feature_license_management,
    feature_scancodeio_integration,
    feature_uploaded_file_archive,
} from "../../commons/functions";
import TabsWithSubMenu from "../../commons/layout/TabsWithSubMenu";
import { useStyles } from "../../commons/layout/themes";
import observations from "../../core/observations";
import crypto_assets from "../../crypto_assets";
import CryptoAssetEmbeddedList from "../../crypto_assets/CryptoAssetEmbeddedList";
import ApiConfigurationCreate from "../../import_observations/api_configurations/ApiConfigurationCreate";
import ApiConfigurationEmbeddedList from "../../import_observations/api_configurations/ApiConfigurationEmbeddedList";
import ImportMenu from "../../import_observations/import/ImportMenu";
import UploadedFileEmbeddedList from "../../import_observations/uploaded_files/UploadedFileEmbeddedList";
import VulnerabilityCheckEmbeddedList from "../../import_observations/vulnerability_checks/VulnerabilityCheckEmbeddedList";
import license_components from "../../licenses/license_components";
import DependencyTreeButton from "../../licenses/license_components/DependencyTreeButton";
import ProductShowLicenseComponents from "../../licenses/license_components/ProductShowLicenseComponents";
import MetricsHeader from "../../metrics/MetricsHeader";
import MetricsSeveritiesCurrent from "../../metrics/MetricsSeveritiesCurrent";
import MetricsSeveritiesTimeline from "../../metrics/MetricsSeveritiesTimeLine";
import MetricsStatusCurrent from "../../metrics/MetricsStatusCurrent";
import notifications from "../../notifications/notifications";
import ProductNotificationSettings from "../../notifications/product_notifications/ProductNotificationSettings";
import WebhookCreate from "../../notifications/webhooks/WebhookCreate";
import WebhookEmbeddedList from "../../notifications/webhooks/WebhookEmbeddedList";
import { REPORT_ENTITY_LICENSE_COMPONENTS } from "../../reports/functions";
import general_rules from "../../rules/general_rules";
import ProductRuleApply from "../../rules/product_rules/ProductRuleApply";
import ProductRuleCreate from "../../rules/product_rules/ProductRuleCreate";
import ProductRuleEmbeddedList from "../../rules/product_rules/ProductRuleEmbeddedList";
import CreateScanCodeIOProject from "../../scancodeio/CreateScanCodeIOProject";
import ScanCodeIOEmbeddedList from "../../scancodeio/ScanCodeIOEmbeddedList";
import BranchCreate from "../branches/BranchCreate";
import BranchEmbeddedList from "../branches/BranchEmbeddedList";
import ShowDefaultBranchObservationsButton from "../branches/ShowDefaultBranchObservationsButton";
import ObservationCreate from "../observations/ObservationCreate";
import ObservationsEmbeddedList from "../observations/ObservationEmbeddedList";
import ProductAuthorizationGroupMemberAdd from "../product_authorization_group_members/ProductAuthorizationGroupMemberAdd";
import ProductAuthorizationGroupMemberEmbeddedList from "../product_authorization_group_members/ProductAuthorizationGroupMemberEmbeddedList";
import ProductInvitationAdd from "../product_members/ProductInvitationAdd";
import ProductInvitationEmbeddedList from "../product_members/ProductInvitationEmbeddedList";
import ProductMemberAdd from "../product_members/ProductMemberAdd";
import ProductMemberEmbeddedList from "../product_members/ProductMemberEmbeddedList";
import ServiceCreate from "../services/ServiceCreate";
import ServiceEmbeddedList from "../services/ServiceEmbeddedList";
import { Product } from "../types";
import { BranchFilterProvider } from "./BranchFilterContext";
import ExportMenu from "./ExportMenu";
import { FilterValuesProvider, useFilterValues } from "./FilterValuesContext";
import ProductHeader from "./ProductHeader";
import ProductReviews from "./ProductReviews";
import ProductShowProduct from "./ProductShowProduct";

const SETTINGS_PATHS = [
    "settings",
    "rules",
    "api_configurations",
    "members",
    "api_token",
    "notifications",
    "webhooks",
    "audit_trail",
];

type ShowActionsProps = {
    filter: any;
    storeKey: string;
};

const ShowActions = (props: ShowActionsProps) => {
    const product = useRecordContext<Product>();
    const { entity } = useFilterValues();
    return (
        <TopToolbar>
            <Stack direction="row" spacing={1} sx={{ justifyContent: "space-between", alignItems: "center" }}>
                <PrevNextButtons
                    filter={props.filter}
                    linkType="show"
                    sort={{ field: "name", order: "ASC" }}
                    queryOptions={{ meta: { api_resource: "product_names" } }}
                    storeKey={props.storeKey}
                />
                {product?.permissions?.includes(PERMISSION_PRODUCT_IMPORT_OBSERVATIONS) && (
                    <ImportMenu product={product} />
                )}
                <ExportMenu product={product} is_product_group={false} />
                {entity === REPORT_ENTITY_LICENSE_COMPONENTS && <DependencyTreeButton product={product} />}
                {product?.permissions?.includes(PERMISSION_PRODUCT_EDIT) && <EditButton />}
            </Stack>
        </TopToolbar>
    );
};

const ProductShow = () => {
    const { id: id } = useParams<any>();
    const { classes } = useStyles();

    let filter = {};
    let storeKey = "products.list";

    const product_group_id = localStorage.getItem("productembeddedlist.product_group");
    if (product_group_id !== null) {
        filter = { product_group: Number(product_group_id) };
        storeKey = "products.embedded";
    }
    const license_policy_id = localStorage.getItem("productembeddedlist.license_policy");
    if (license_policy_id !== null) {
        filter = { license_policy: Number(license_policy_id) };
        storeKey = "products.embedded";
    }
    const component_id = localStorage.getItem("productembeddedlist.component");
    if (component_id !== null) {
        filter = { component: Number(component_id) };
        storeKey = "products.component";
    }

    return (
        // The key resets the branches of the filters when another product is shown
        <BranchFilterProvider key={id}>
            <FilterValuesProvider>
                <ProductHeader />
                <Show actions={<ShowActions filter={filter} storeKey={storeKey} />}>
                    <WithRecord
                        render={(product) => (
                            <TabbedShowLayout
                                tabs={
                                    <TabsWithSubMenu
                                        variant="scrollable"
                                        scrollButtons="auto"
                                        subMenuLabel="Settings"
                                        subMenuIcon={<SettingsIcon />}
                                        subMenuPaths={SETTINGS_PATHS}
                                    />
                                }
                            >
                                <Tab label="Observations" icon={<observations.icon />}>
                                    <Stack
                                        direction="row"
                                        spacing={2}
                                        sx={{
                                            alignItems: "center",
                                        }}
                                    >
                                        <ShowDefaultBranchObservationsButton product={product} />
                                        {product?.permissions?.includes(PERMISSION_OBSERVATION_CREATE) && (
                                            <ObservationCreate
                                                id={product.id}
                                                risk_acceptance_expiry_date_calculated={
                                                    product.risk_acceptance_expiry_date_calculated
                                                }
                                            />
                                        )}
                                    </Stack>
                                    <ObservationsEmbeddedList product={product} />
                                </Tab>
                                <Tab label="Metrics" path="metrics" icon={<BarChartIcon />}>
                                    <MetricsHeader repository_default_branch={product.repository_default_branch_name} />
                                    <Stack
                                        direction="row"
                                        spacing={2}
                                        sx={{
                                            marginTop: 1,
                                            marginBottom: 1,
                                        }}
                                    >
                                        <MetricsSeveritiesCurrent product_id={product.id} />
                                        <MetricsSeveritiesTimeline product_id={product.id} />
                                        <MetricsStatusCurrent product_id={product.id} />
                                    </Stack>
                                </Tab>
                                {product.observation_reviews +
                                    product.observation_log_approvals +
                                    product.product_rule_approvals >
                                    0 && (
                                    <Tab
                                        label="Reviews"
                                        path="reviews"
                                        icon={
                                            <Badge
                                                badgeContent={
                                                    product.observation_reviews +
                                                    product.observation_log_approvals +
                                                    product.product_rule_approvals
                                                }
                                                color="secondary"
                                            >
                                                <ChecklistIcon />
                                            </Badge>
                                        }
                                    >
                                        <ProductReviews product={product} />
                                    </Tab>
                                )}
                                <Tab label="Vulnerability Checks" path="vulnerability_checks" icon={<FactCheckIcon />}>
                                    <VulnerabilityCheckEmbeddedList product={product} long_list={true} />
                                    {feature_uploaded_file_archive() &&
                                        product?.permissions?.includes(PERMISSION_PRODUCT_AUDIT_TRAIL_VIEW) && (
                                            <Fragment>
                                                <Divider sx={{ marginTop: 2, marginBottom: 2 }} />
                                                <Typography variant="h6">Uploaded files</Typography>
                                                <UploadedFileEmbeddedList product={product} />
                                            </Fragment>
                                        )}
                                </Tab>
                                <Tab
                                    label={
                                        <Fragment>
                                            <Typography className={classes.tabFont}>Branches</Typography>
                                            <Typography className={classes.tabFont}>Versions</Typography>
                                        </Fragment>
                                    }
                                    path="branches"
                                    icon={<AccountTreeIcon />}
                                >
                                    {product?.permissions?.includes(PERMISSION_BRANCH_CREATE) && (
                                        <BranchCreate product={product} />
                                    )}
                                    <BranchEmbeddedList product={product} />
                                </Tab>
                                <Tab label="Services" path="services" icon={<ConstructionIcon />}>
                                    {product?.permissions?.includes(PERMISSION_SERVICE_CREATE) && (
                                        <ServiceCreate product={product} />
                                    )}
                                    <ServiceEmbeddedList product={product} />
                                </Tab>
                                {feature_license_management() && product.has_licenses && (
                                    <Tab
                                        label={
                                            <Fragment>
                                                <Typography className={classes.tabFont}>Licenses</Typography>
                                                <Typography className={classes.tabFont}>Components</Typography>
                                            </Fragment>
                                        }
                                        path="licenses"
                                        icon={<license_components.icon />}
                                    >
                                        <ProductShowLicenseComponents product={product} />
                                    </Tab>
                                )}
                                {feature_crypto_assets() && product.has_crypto_assets && (
                                    <Tab label="Crypto Assets" path="crypto_assets" icon={<crypto_assets.icon />}>
                                        <CryptoAssetEmbeddedList product={product} />
                                    </Tab>
                                )}
                                <Tab label="Settings" path="settings" icon={<SettingsIcon />}>
                                    {/* Keyed, so that the sections start closed again for the next product. */}
                                    <ProductShowProduct key={product.id} product={product} />
                                </Tab>
                                <Tab label="Rules" path="rules" icon={<general_rules.icon />}>
                                    <Stack
                                        direction="row"
                                        spacing={2}
                                        sx={{
                                            alignItems: "center",
                                        }}
                                    >
                                        {product?.permissions?.includes(PERMISSION_PRODUCT_RULE_CREATE) && (
                                            <ProductRuleCreate product={product} />
                                        )}
                                        {product?.permissions?.includes(PERMISSION_PRODUCT_RULE_APPLY) && (
                                            <ProductRuleApply product={product} />
                                        )}
                                    </Stack>
                                    <ProductRuleEmbeddedList product={product} />
                                </Tab>
                                <Tab label="API Configurations" path="api_configurations" icon={<UploadIcon />}>
                                    {product?.permissions?.includes(PERMISSION_API_CONFIGURATION_CREATE) && (
                                        <ApiConfigurationCreate id={product.id} />
                                    )}
                                    <ApiConfigurationEmbeddedList product={product} />
                                </Tab>
                                {feature_scancodeio_integration() &&
                                    feature_license_management() &&
                                    product?.permissions?.includes(PERMISSION_PRODUCT_EDIT) && (
                                        <Tab label="ScanCode.io" path="scancodeio" icon={<DocumentScannerIcon />}>
                                            <CreateScanCodeIOProject product={product} />
                                            <ScanCodeIOEmbeddedList product={product} />
                                        </Tab>
                                    )}
                                <Tab label="Members" path="members" icon={<PeopleAltIcon />}>
                                    <Typography variant="h6">User members</Typography>
                                    {product?.permissions?.includes(PERMISSION_PRODUCT_MEMBER_CREATE) && (
                                        <ProductMemberAdd id={product.id} />
                                    )}
                                    <ProductMemberEmbeddedList product={product} />
                                    {feature_email_invitations() &&
                                        product?.permissions?.includes(PERMISSION_PRODUCT_MEMBER_CREATE) && (
                                            <Fragment>
                                                <Divider sx={{ marginTop: 2, marginBottom: 2 }} />
                                                <Typography variant="h6">Invitations</Typography>
                                                <ProductInvitationAdd id={product.id} />
                                                <ProductInvitationEmbeddedList product={product} />
                                            </Fragment>
                                        )}

                                    <Divider sx={{ marginTop: 2, marginBottom: 2 }} />
                                    <Typography variant="h6">Authorization group members</Typography>
                                    {product?.permissions?.includes(
                                        PERMISSION_PRODUCT_AUTHORIZATION_GROUP_MEMBER_CREATE
                                    ) && <ProductAuthorizationGroupMemberAdd id={product.id} />}
                                    <ProductAuthorizationGroupMemberEmbeddedList product={product} />
                                </Tab>
                                <Tab label="API Token" path="api_token" icon={<TokenIcon />}>
                                    {product?.permissions?.includes(PERMISSION_PRODUCT_API_TOKEN_CREATE) && (
                                        <ApiTokenCreate type="product" product={product} />
                                    )}
                                    <ApiTokenEmbeddedList type="product" product={product} />
                                </Tab>
                                <Tab label="Notifications" path="notifications" icon={<notifications.icon />}>
                                    <ProductNotificationSettings product={product} />
                                </Tab>
                                <Tab label="Webhooks" path="webhooks" icon={<WebhookIcon />}>
                                    {product?.permissions?.includes(PERMISSION_WEBHOOK_CREATE) && (
                                        <WebhookCreate product={product} />
                                    )}
                                    <WebhookEmbeddedList product={product} />
                                </Tab>
                                {feature_audit_trail() &&
                                    product?.permissions?.includes(PERMISSION_PRODUCT_AUDIT_TRAIL_VIEW) && (
                                        <Tab label="Audit Trail" path="audit_trail" icon={<audit_trail.icon />}>
                                            <ProductAuditEventEmbeddedList product={product} />
                                        </Tab>
                                    )}
                            </TabbedShowLayout>
                        )}
                    />
                </Show>
            </FilterValuesProvider>
        </BranchFilterProvider>
    );
};

export default ProductShow;
