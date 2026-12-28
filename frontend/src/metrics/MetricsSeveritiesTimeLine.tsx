import { Box, MenuItem, Paper, Select, SelectChangeEvent, Typography } from "@mui/material";
import {
    CategoryScale,
    Chart as ChartJS,
    Filler,
    Legend,
    LineElement,
    LinearScale,
    PointElement,
    Title,
    Tooltip,
} from "chart.js";
import { useEffect, useState } from "react";
import { Identifier, useNotify } from "react-admin";
import { Line } from "react-chartjs-2";

import { getSettingsMetricsTimespanInDays, saveSettingsMetricsTimespan } from "../access_control/users/functions";
import { format_date, get_severity_color } from "../commons/functions";
import { httpClient } from "../commons/ra-data-django-rest-framework";
import { TIME_RANGES } from "../commons/types";
import {
    OBSERVATION_SEVERITY_CRITICAL,
    OBSERVATION_SEVERITY_HIGH,
    OBSERVATION_SEVERITY_LOW,
    OBSERVATION_SEVERITY_MEDIUM,
    OBSERVATION_SEVERITY_NONE,
    OBSERVATION_SEVERITY_UNKNOWN,
} from "../core/types";
import { getBackgroundColor, getElevation, getFontColor, getGridColor } from "./functions";

interface MetricsSeveritiesTimelineProps {
    product_id: Identifier | undefined;
    on_dashboard?: boolean;
}

const MetricsSeveritiesTimeline = (props: MetricsSeveritiesTimelineProps) => {
    const [chart_data, setChartData] = useState<{ labels: string[]; datasets: any[] }>({ labels: [], datasets: [] });
    const [selected_range, setSelectedRange] = useState<number>();
    // Read with every rendering, because the user is loaded after the first one when signed in with OIDC
    const time_range = selected_range ?? getSettingsMetricsTimespanInDays();
    const notify = useNotify();

    function get_metrics(date_string: string, metrics_data: any) {
        const metrics = metrics_data[date_string]; // eslint-disable-line security/detect-object-injection
        if (metrics) {
            return metrics;
        } else {
            return {
                active_critical: 0,
                active_high: 0,
                active_medium: 0,
                active_low: 0,
                active_none: 0,
                active_unknown: 0,
            };
        }
    }

    useEffect(() => {
        let ignore = false;

        let url =
            window.__RUNTIME_CONFIG__.API_BASE_URL +
            "/metrics/product_metrics_timeline/?age=Past%20" +
            time_range +
            "%20days";
        if (props.product_id) {
            url += "&product_id=" + props.product_id;
        }

        httpClient(url, {
            method: "GET",
        })
            .then((result) => {
                if (ignore) {
                    return;
                }

                const critical_observations = [];
                const high_observations = [];
                const medium_observations = [];
                const low_observations = [];
                const none_observations = [];
                const unknown_observations = [];
                const days = [];

                // The newest day of the server can differ from the UTC date, because it uses its own time zone
                const last_day = Object.keys(result.json).pop() ?? new Date().toISOString().split("T")[0];

                let metrics;
                for (let i = time_range - 1; i >= 0; i--) {
                    const date_string = new Date(Date.parse(last_day) - i * 24 * 60 * 60 * 1000)
                        .toISOString()
                        .split("T")[0];
                    // Parsed as local time, otherwise the label could show the day before
                    days.push(format_date(new Date(date_string + "T00:00:00")));
                    metrics = get_metrics(date_string, result.json);
                    critical_observations.push(metrics.active_critical);
                    high_observations.push(metrics.active_high);
                    medium_observations.push(metrics.active_medium);
                    low_observations.push(metrics.active_low);
                    none_observations.push(metrics.active_none);
                    unknown_observations.push(metrics.active_unknown);
                }

                const data_sets = [
                    {
                        fill: true,
                        label: OBSERVATION_SEVERITY_UNKNOWN,
                        data: unknown_observations,
                        borderColor: getBackgroundColor(),
                        backgroundColor: get_severity_color(OBSERVATION_SEVERITY_UNKNOWN),
                        cubicInterpolationMode: "monotone",
                    },
                    {
                        fill: true,
                        label: OBSERVATION_SEVERITY_NONE,
                        data: none_observations,
                        borderColor: getBackgroundColor(),
                        backgroundColor: get_severity_color(OBSERVATION_SEVERITY_NONE),
                        cubicInterpolationMode: "monotone",
                    },
                    {
                        fill: true,
                        label: OBSERVATION_SEVERITY_LOW,
                        data: low_observations,
                        borderColor: getBackgroundColor(),
                        backgroundColor: get_severity_color(OBSERVATION_SEVERITY_LOW),
                        cubicInterpolationMode: "monotone",
                    },
                    {
                        fill: true,
                        label: OBSERVATION_SEVERITY_MEDIUM,
                        data: medium_observations,
                        borderColor: getBackgroundColor(),
                        backgroundColor: get_severity_color(OBSERVATION_SEVERITY_MEDIUM),
                        cubicInterpolationMode: "monotone",
                    },
                    {
                        fill: true,
                        label: OBSERVATION_SEVERITY_HIGH,
                        data: high_observations,
                        borderColor: getBackgroundColor(),
                        backgroundColor: get_severity_color(OBSERVATION_SEVERITY_HIGH),
                        cubicInterpolationMode: "monotone",
                    },
                    {
                        fill: true,
                        label: OBSERVATION_SEVERITY_CRITICAL,
                        data: critical_observations,
                        borderColor: getBackgroundColor(),
                        backgroundColor: get_severity_color(OBSERVATION_SEVERITY_CRITICAL),
                        cubicInterpolationMode: "monotone",
                    },
                ];
                setChartData({ labels: days, datasets: data_sets });
            })
            .catch((error) => {
                if (ignore) {
                    return;
                }
                setChartData({ labels: [], datasets: [] });
                if (error !== undefined) {
                    notify(error.message, {
                        type: "warning",
                    });
                } else {
                    notify("Error while loading metrics", {
                        type: "warning",
                    });
                }
            });
        return () => {
            ignore = true;
        };
    }, [props.product_id, time_range]); // eslint-disable-line react-hooks/exhaustive-deps

    ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Filler, Legend);

    return (
        <Paper
            elevation={getElevation(props.on_dashboard)}
            sx={{
                aspectRatio: "1",
                display: "flex",
                flexDirection: "column",
                minWidth: 0,
                // The canvas has a fixed width, without this the card would not shrink with the window
                contain: "inline-size",
                width: "33%",
            }}
        >
            <Box
                sx={{
                    alignItems: "center",
                    display: "flex",
                    gap: 1,
                    justifyContent: "space-between",
                    padding: 1,
                }}
            >
                <Typography sx={{ color: getFontColor(), fontSize: "12px", fontWeight: "bold" }}>
                    Severities of active observations
                </Typography>
                <Select
                    onChange={(event: SelectChangeEvent<string>) => {
                        const timeRange = TIME_RANGES.find((range) => String(range.days) === event.target.value);
                        if (!timeRange) return;
                        setSelectedRange(timeRange.days);
                        saveSettingsMetricsTimespan(timeRange.setting);
                    }}
                    SelectDisplayProps={{ "aria-label": "Time range" }}
                    size="small"
                    sx={{ fontSize: "12px", "& .MuiSelect-select": { paddingY: 0.5 } }}
                    value={String(time_range)}
                >
                    {TIME_RANGES.map((range) => (
                        <MenuItem key={range.days} value={String(range.days)}>
                            Last {range.days} days
                        </MenuItem>
                    ))}
                </Select>
            </Box>
            <Box sx={{ flex: 1, minHeight: 0, position: "relative" }}>
                <Line
                    data={chart_data}
                    options={{
                        scales: {
                            y: {
                                min: 0,
                                suggestedMax: 5,
                                ticks: {
                                    precision: 0,
                                    color: getFontColor(),
                                },
                                stacked: true,
                                grid: {
                                    color: getGridColor(),
                                },
                            },
                            x: {
                                ticks: {
                                    color: getFontColor(),
                                },
                                grid: {
                                    color: getGridColor(),
                                },
                            },
                        },
                        borderColor: getBackgroundColor(),
                        maintainAspectRatio: false,
                        responsive: true,
                        plugins: {
                            legend: {
                                display: true,
                                position: "bottom",
                                labels: {
                                    color: getFontColor(),
                                },
                            },
                        },
                    }}
                />
            </Box>
        </Paper>
    );
};

export default MetricsSeveritiesTimeline;
