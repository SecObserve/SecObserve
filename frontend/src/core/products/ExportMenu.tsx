import { faFileCsv, faFileExcel } from "@fortawesome/free-solid-svg-icons";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import DownloadIcon from "@mui/icons-material/Download";
import PivotTableChartIcon from "@mui/icons-material/PivotTableChart";
import SyncIcon from "@mui/icons-material/Sync";
import ViewQuiltIcon from "@mui/icons-material/ViewQuilt";
import { ListItemIcon } from "@mui/material";
import Button from "@mui/material/Button";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import queryString from "query-string";
import { Fragment, MouseEvent, useState } from "react";
import { useNotify } from "react-admin";
import { useNavigate } from "react-router-dom";

import { fetch_get } from "../../access_control/auth_provider/fetch_instance";
import { resolveDateFilters } from "../../commons/custom_fields/DateRangeFilter";
import { feature_crypto_assets, feature_license_management, getIconAndFontColor } from "../../commons/functions";
import { getOrderingQuery, httpClient } from "../../commons/ra-data-django-rest-framework";
import reports from "../../reports";
import {
    REPORT_ENTITY_CRYPTO_ASSETS,
    REPORT_ENTITY_LICENSE_COMPONENTS,
    REPORT_ENTITY_OBSERVATIONS,
    saveAsReport,
} from "../../reports/functions";
import { useFilterValues } from "./FilterValuesContext";

interface ExportMenuProps {
    product: any;
    is_product_group: boolean;
}

const ExportMenu = (props: ExportMenuProps) => {
    const notify = useNotify();
    const navigate = useNavigate();
    const { entity, filterValues, sort } = useFilterValues();
    const observationsSelected = entity === REPORT_ENTITY_OBSERVATIONS;
    const licensesSelected = entity === REPORT_ENTITY_LICENSE_COMPONENTS;
    const cryptoAssetsSelected = entity === REPORT_ENTITY_CRYPTO_ASSETS;
    const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);
    const [exporting, setExporting] = useState(false);
    const open = Boolean(anchorEl);
    const handleClick = (event: MouseEvent<HTMLButtonElement>) => {
        setAnchorEl(event.currentTarget);
    };
    const handleClose = () => {
        setAnchorEl(null);
    };

    // Exports of large product groups take a while, the button shows a spinner and can't start them twice
    const startExport = (message: string) => {
        setExporting(true);
        notify(message + " export started", { type: "info" });
    };

    const observationsFilename = (suffix: string) => {
        return props.product.name.replace(/[\\/:*?"<>|\s]+/g, "_") + "_" + suffix;
    };

    const exportDataCsv = async (url: string, filename: string, message: string) => {
        startExport(message);
        fetch_get(url)
            .then(async function (response) {
                const blob = new Blob([await response.text()], { type: "text/csv" });
                const url = window.URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = url;
                link.download = filename;
                link.click();

                notify(message + " downloaded", {
                    type: "success",
                });
            })
            .catch(function (error) {
                notify(error.message, {
                    type: "warning",
                });
            })
            .finally(() => setExporting(false));
        handleClose();
    };

    const exportDataExcel = async (url: string, filename: string, message: string) => {
        startExport(message);
        fetch_get(url)
            .then(async function (response) {
                const blob = new Blob([await response.arrayBuffer()], {
                    type: "application/zip",
                });
                const url = window.URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = url;
                link.download = filename;
                link.click();

                notify(message + " downloaded", {
                    type: "success",
                });
            })
            .catch(function (error) {
                notify(error.message, {
                    type: "warning",
                });
            })
            .finally(() => setExporting(false));
        handleClose();
    };

    const exportCodeChartaMetrics = async () => {
        exportDataCsv(
            "/metrics/export_codecharta?product_id=" + props.product.id,
            "secobserve_codecharta_metrics.csv",
            "CodeCharta metrics"
        );
    };

    const currentViewQuery = (relative = false) =>
        queryString.stringify({
            ...resolveDateFilters(filterValues ?? {}, relative),
            ...(sort ? getOrderingQuery({ sort }) : {}),
            ...(props.is_product_group ? { product_group: props.product.id } : { product: props.product.id }),
        });

    const exportCurrentViewExcel = async () => {
        exportDataExcel(
            "/observations/export_excel/?" + currentViewQuery(),
            observationsFilename("current_selection_observations.xlsx"),
            "Observations"
        );
    };

    const exportCurrentViewCsv = async () => {
        exportDataCsv(
            "/observations/export_csv/?" + currentViewQuery(),
            observationsFilename("current_selection_observations.csv"),
            "Observations"
        );
    };

    const exportAllObservationsExcel = async () => {
        exportDataExcel(
            "/products/" + props.product.id + "/export_observations_excel/",
            observationsFilename("all_observations.xlsx"),
            "Observations"
        );
    };

    const exportOpenObservationsExcel = async () => {
        exportDataExcel(
            "/products/" +
                props.product.id +
                "/export_observations_excel/?status=Open&status=Affected&status=In%20review",
            observationsFilename("active_observations.xlsx"),
            "Observations"
        );
    };

    const exportAllObservationsCsv = async () => {
        exportDataCsv(
            "/products/" + props.product.id + "/export_observations_csv/",
            observationsFilename("all_observations.csv"),
            "Observations"
        );
    };

    const exportOpenObservationsCsv = async () => {
        exportDataCsv(
            "/products/" +
                props.product.id +
                "/export_observations_csv/?status=Open&status=Affected&status=In%20review",
            observationsFilename("active_observations.csv"),
            "Observations"
        );
    };

    const exportMetricsExcel = async () => {
        exportDataExcel(
            "/metrics/export_excel?product_id=" + props.product.id,
            "product_metrics.xlsx",
            "Product Metrics"
        );
    };

    const exportMetricsCsv = async () => {
        exportDataCsv("/metrics/export_csv?product_id=" + props.product.id, "product_metrics.csv", "Product Metrics");
    };

    const exportLicenseComponentsExcel = async () => {
        exportDataExcel(
            "/products/" + props.product.id + "/export_license_components_excel/",
            "license_component.xlsx",
            "License Components"
        );
    };

    const exportLicenseComponentsCsv = async () => {
        exportDataCsv(
            "/products/" + props.product.id + "/export_license_components_csv/",
            "license_component.csv",
            "License Components"
        );
    };

    const exportCryptoAssetsExcel = async () => {
        exportDataExcel(
            "/crypto_assets/export_excel/?ordering=name&product=" + props.product.id,
            observationsFilename("crypto_assets.xlsx"),
            "Crypto Assets"
        );
    };

    const exportCryptoAssetsCsv = async () => {
        exportDataCsv(
            "/crypto_assets/export_csv/?ordering=name&product=" + props.product.id,
            observationsFilename("crypto_assets.csv"),
            "Crypto Assets"
        );
    };

    const synchronizeIssues = async () => {
        httpClient(window.__RUNTIME_CONFIG__.API_BASE_URL + "/products/" + props.product.id + "/synchronize_issues/", {
            method: "POST",
        })
            .then(() => {
                notify("Synchronization of issues started in background", { type: "success" });
            })
            .catch((error) => {
                notify(error.message, { type: "warning" });
            });
        handleClose();
    };

    const showLicenseExport = (): boolean => {
        return (
            feature_license_management() &&
            props.product &&
            props.product.forbidden_licenses_count +
                props.product.review_required_licenses_count +
                props.product.unknown_licenses_count +
                props.product.allowed_licenses_count +
                props.product.ignored_licenses_count >
                0
        );
    };

    // Product groups have no crypto assets of their own
    const showCryptoAssetExport = (): boolean => feature_crypto_assets() && props.product?.has_crypto_assets;

    const dividerBeforeCryptoAssets = showCryptoAssetExport() || props.product?.issue_tracker_active;

    return (
        <Fragment>
            <Button
                id="export-button"
                aria-controls={open ? "export-menu" : undefined}
                aria-haspopup="true"
                aria-expanded={open ? "true" : undefined}
                onClick={handleClick}
                size="small"
                sx={{ paddingTop: 0, paddingBottom: 0, paddingLeft: "5px", paddingRight: "5px" }}
                startIcon={<DownloadIcon />}
                loading={exporting}
                loadingPosition="start"
            >
                Export
            </Button>
            <Menu
                id="basic-menu"
                anchorEl={anchorEl}
                open={open}
                onClose={handleClose}
                slotProps={{
                    list: {
                        "aria-labelledby": "basic-button",
                    },
                }}
            >
                {observationsSelected && (
                    <MenuItem onClick={exportCurrentViewExcel}>
                        <ListItemIcon>
                            <FontAwesomeIcon icon={faFileExcel} color={getIconAndFontColor()} />
                        </ListItemIcon>
                        Current selection / Excel
                    </MenuItem>
                )}
                {observationsSelected && (
                    <MenuItem onClick={exportCurrentViewCsv}>
                        <ListItemIcon>
                            <FontAwesomeIcon icon={faFileCsv} color={getIconAndFontColor()} />
                        </ListItemIcon>
                        Current selection / CSV
                    </MenuItem>
                )}
                {observationsSelected && (
                    <MenuItem
                        onClick={() => {
                            navigate("/pivot_table?" + currentViewQuery());
                            handleClose();
                        }}
                    >
                        <ListItemIcon>
                            <PivotTableChartIcon sx={{ color: getIconAndFontColor() }} />
                        </ListItemIcon>
                        Current selection / Pivot Table
                    </MenuItem>
                )}
                {observationsSelected && (
                    <MenuItem
                        onClick={() => {
                            saveAsReport(navigate, REPORT_ENTITY_OBSERVATIONS, currentViewQuery(true));
                            handleClose();
                        }}
                        divider
                    >
                        <ListItemIcon>
                            <reports.icon sx={{ color: getIconAndFontColor() }} />
                        </ListItemIcon>
                        Current selection / Save as report
                    </MenuItem>
                )}
                <MenuItem onClick={exportOpenObservationsExcel}>
                    <ListItemIcon>
                        <FontAwesomeIcon icon={faFileExcel} color={getIconAndFontColor()} />
                    </ListItemIcon>
                    Active observations / Excel
                </MenuItem>
                <MenuItem onClick={exportOpenObservationsCsv} divider>
                    <ListItemIcon>
                        <FontAwesomeIcon icon={faFileCsv} color={getIconAndFontColor()} />
                    </ListItemIcon>
                    Active observations / CSV
                </MenuItem>
                <MenuItem onClick={exportAllObservationsExcel}>
                    <ListItemIcon>
                        <FontAwesomeIcon icon={faFileExcel} color={getIconAndFontColor()} />
                    </ListItemIcon>
                    All observations / Excel
                </MenuItem>
                <MenuItem onClick={exportAllObservationsCsv} divider>
                    <ListItemIcon>
                        <FontAwesomeIcon icon={faFileCsv} color={getIconAndFontColor()} />
                    </ListItemIcon>
                    All observations / CSV
                </MenuItem>
                <MenuItem onClick={exportMetricsExcel}>
                    <ListItemIcon>
                        <FontAwesomeIcon icon={faFileExcel} color={getIconAndFontColor()} />
                    </ListItemIcon>
                    Metrics / Excel
                </MenuItem>
                <MenuItem
                    onClick={exportMetricsCsv}
                    divider={!props.is_product_group || (props.is_product_group && showLicenseExport())}
                >
                    <ListItemIcon>
                        <FontAwesomeIcon icon={faFileCsv} color={getIconAndFontColor()} />
                    </ListItemIcon>
                    Metrics / CSV
                </MenuItem>
                {!props.is_product_group && (
                    <MenuItem
                        onClick={exportCodeChartaMetrics}
                        divider={showLicenseExport() || dividerBeforeCryptoAssets}
                    >
                        <ListItemIcon>
                            <ViewQuiltIcon sx={{ color: getIconAndFontColor() }} />
                        </ListItemIcon>
                        CodeCharta metrics
                    </MenuItem>
                )}
                {showLicenseExport() && (
                    <MenuItem onClick={exportLicenseComponentsExcel}>
                        <ListItemIcon>
                            <FontAwesomeIcon icon={faFileExcel} color={getIconAndFontColor()} />
                        </ListItemIcon>
                        All licenses / Excel
                    </MenuItem>
                )}
                {showLicenseExport() && (
                    <MenuItem
                        onClick={exportLicenseComponentsCsv}
                        divider={!licensesSelected && dividerBeforeCryptoAssets}
                    >
                        <ListItemIcon>
                            <FontAwesomeIcon icon={faFileCsv} color={getIconAndFontColor()} />
                        </ListItemIcon>
                        All licenses / CSV
                    </MenuItem>
                )}
                {licensesSelected && (
                    <MenuItem
                        onClick={() => {
                            saveAsReport(navigate, REPORT_ENTITY_LICENSE_COMPONENTS, currentViewQuery(true));
                            handleClose();
                        }}
                        divider={dividerBeforeCryptoAssets}
                    >
                        <ListItemIcon>
                            <reports.icon sx={{ color: getIconAndFontColor() }} />
                        </ListItemIcon>
                        Current selection / Save as report
                    </MenuItem>
                )}
                {showCryptoAssetExport() && (
                    <MenuItem onClick={exportCryptoAssetsExcel}>
                        <ListItemIcon>
                            <FontAwesomeIcon icon={faFileExcel} color={getIconAndFontColor()} />
                        </ListItemIcon>
                        All crypto assets / Excel
                    </MenuItem>
                )}
                {showCryptoAssetExport() && (
                    <MenuItem
                        onClick={exportCryptoAssetsCsv}
                        divider={!cryptoAssetsSelected && props.product?.issue_tracker_active}
                    >
                        <ListItemIcon>
                            <FontAwesomeIcon icon={faFileCsv} color={getIconAndFontColor()} />
                        </ListItemIcon>
                        All crypto assets / CSV
                    </MenuItem>
                )}
                {cryptoAssetsSelected && (
                    <MenuItem
                        onClick={() => {
                            saveAsReport(navigate, REPORT_ENTITY_CRYPTO_ASSETS, currentViewQuery(true));
                            handleClose();
                        }}
                        divider={props.product?.issue_tracker_active}
                    >
                        <ListItemIcon>
                            <reports.icon sx={{ color: getIconAndFontColor() }} />
                        </ListItemIcon>
                        Current selection / Save as report
                    </MenuItem>
                )}
                {!props.is_product_group && props.product?.issue_tracker_active && (
                    <MenuItem onClick={synchronizeIssues}>
                        <ListItemIcon>
                            <SyncIcon sx={{ color: getIconAndFontColor() }} />
                        </ListItemIcon>
                        Synchronize issues
                    </MenuItem>
                )}
            </Menu>
        </Fragment>
    );
};

export default ExportMenu;
