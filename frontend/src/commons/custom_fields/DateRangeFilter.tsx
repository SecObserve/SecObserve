import CalendarMonthIcon from "@mui/icons-material/CalendarMonth";
import {
    Button,
    Chip,
    InputAdornment,
    Popover,
    Stack,
    TextField,
    ToggleButton,
    ToggleButtonGroup,
} from "@mui/material";
import { KeyboardEvent, MouseEvent, useState } from "react";
import { useListContext } from "react-admin";

import { date_format_locales, settings_date_format } from "../functions";
import { DATE_FORMAT_ISO8601 } from "../types";

// The filter state keeps the token, so saved queries and shared links stay relative.
const PRESETS = [
    { token: "Today", label: "Today", days: 0, age: "Today" },
    { token: "7 days", label: "Last 7 days", days: 7, age: "Past 7 days" },
    { token: "30 days", label: "Last 30 days", days: 30, age: "Past 30 days" },
    { token: "90 days", label: "Last 90 days", days: 90, age: "Past 90 days" },
    { token: "1 year", label: "Last year", days: 365, age: "Past 365 days" },
];

const DATE_SOURCES = ["created", "last_observation_log", "import_last_seen"];
// Its presets are sent as the existing age filter, to keep the backend's semantics of the last change.
const AGE_SOURCE = "last_observation_log";

const DAY = /^\d{4}-\d{2}-\d{2}$/;

// The only place that decides in which time zone a calendar day starts.
export const startOfDay = (day?: string, addDays = 0): Date => {
    const date = day ? new Date(day + "T00:00:00") : new Date();
    return new Date(date.getFullYear(), date.getMonth(), date.getDate() + addDays);
};

// A custom range is stored as "2026-09-26..2026-10-02", either side may be empty.
const parseRange = (value: unknown): [string, string] | undefined => {
    if (typeof value !== "string") {
        return undefined;
    }
    const [from = "", to = "", ...rest] = value.split("..");
    const isDay = (day: string) => day === "" || (DAY.test(day) && !isNaN(startOfDay(day).getTime()));
    if (rest.length > 0 || (!from && !to) || !isDay(from) || !isDay(to)) {
        return undefined;
    }
    return [from, to];
};

// The API parameter for a preset, computed by the backend at each request
const ageParam = (source: string) => (source === AGE_SOURCE ? "age" : source + "_age");

const dateParams = (source: string, value: unknown, relative: boolean): [string, string][] => {
    const preset = PRESETS.find((preset) => preset.token === value);
    if (preset) {
        // A saved report keeps "Last 30 days" instead of fixed dates
        if (relative || source === AGE_SOURCE) {
            return [[ageParam(source), preset.age]];
        }
        return [[source + "_after", startOfDay(undefined, -preset.days).toISOString()]];
    }
    const range = parseRange(value);
    if (!range) {
        return [];
    }
    const params: [string, string][] = [];
    if (range[0]) {
        params.push([source + "_after", startOfDay(range[0]).toISOString()]);
    }
    if (range[1]) {
        params.push([source + "_before", new Date(startOfDay(range[1], 1).getTime() - 1).toISOString()]);
    }
    return params;
};

// Resolves the stored date filters to API parameters, at the time of the request.
// relative keeps the presets as tokens, only the observation filter knows them as <source>_age
export const resolveDateFilters = (filter: Record<string, any>, relative = false): Record<string, any> =>
    Object.fromEntries(
        Object.entries(filter).flatMap(([key, value]) =>
            DATE_SOURCES.includes(key) ? dateParams(key, value, relative) : [[key, value]]
        )
    );

const toDay = (value: unknown): string => {
    const date = new Date(typeof value === "string" ? value : "");
    // The Swedish locale formats a date as 2026-10-01
    return isNaN(date.getTime()) ? "" : date.toLocaleDateString("sv-SE");
};

// The inverse of resolveDateFilters with relative, to show the filters of a saved report in a list.
// shortcut: fixed dates can be off by a day when the report was saved in another time zone, store the days to fix it
export const restoreDateFilters = (params: Record<string, any>): Record<string, any> => {
    const isDateParam = (key: string) =>
        DATE_SOURCES.some((source) => [ageParam(source), source + "_after", source + "_before"].includes(key));
    const dateFilters = DATE_SOURCES.flatMap((source) => {
        const preset = PRESETS.find((preset) => preset.age === params[ageParam(source)]);
        if (preset) {
            return [[source, preset.token]];
        }
        const from = toDay(params[source + "_after"]);
        const to = toDay(params[source + "_before"]);
        return from || to ? [[source, from + ".." + to]] : [];
    });
    return Object.fromEntries([...Object.entries(params).filter(([key]) => !isDateParam(key)), ...dateFilters]);
};

const formatDay = (day: string, withYear: boolean) =>
    new Date(day + "T00:00:00").toLocaleDateString(date_format_locales(settings_date_format()), {
        day: "2-digit",
        month: "2-digit",
        // Without the year the locale of ISO 8601 renders 01/10 instead of a date like 2026-10-01
        year: withYear || settings_date_format() === DATE_FORMAT_ISO8601 ? "numeric" : undefined,
    });

const displayValue = (value: unknown): string => {
    const preset = PRESETS.find((preset) => preset.token === value);
    if (preset) {
        return preset.label;
    }
    const range = parseRange(value);
    if (!range) {
        return "";
    }
    const [from, to] = range;
    if (from && to) {
        return formatDay(from, from.slice(0, 4) !== to.slice(0, 4)) + " – " + formatDay(to, true);
    }
    return from ? "From " + formatDay(from, true) : "Until " + formatDay(to, true);
};

type DateRangeField = {
    source: string;
    label: string;
};

interface DateRangeFilterProps {
    fields: DateRangeField[];
    alwaysOn?: boolean;
}

export const DateRangeFilter = ({ fields }: DateRangeFilterProps) => {
    const { filterValues, displayedFilters, setFilters } = useListContext();
    const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);
    const [source, setSource] = useState(fields[0].source);
    const [from, setFrom] = useState("");
    const [to, setTo] = useState("");

    const handlesAge = fields.some((field) => field.source === AGE_SOURCE);
    const values = new Map(Object.entries(filterValues));
    let field = fields.find((field) => values.get(field.source));
    let value = field ? values.get(field.source) : undefined;
    // Stored filters from before this control still carry the age filter
    const agePreset = PRESETS.find((preset) => preset.age === filterValues.age);
    if (!field && handlesAge && agePreset) {
        field = fields.find((field) => field.source === AGE_SOURCE);
        value = agePreset.token;
    }
    const current = field ?? fields[0];
    // An empty filter with several fields must not look like a filter of only one of them
    const label = field || fields.length === 1 ? current.label : "Dates";
    const text = displayValue(value);

    const open = (event: MouseEvent<HTMLElement> | KeyboardEvent<HTMLElement>) => {
        const range = parseRange(value);
        setSource(current.source);
        setFrom(range ? range[0] : "");
        setTo(range ? range[1] : "");
        setAnchorEl(event.currentTarget);
    };

    const apply = (newValue?: string) => {
        const remaining = Object.fromEntries(
            Object.entries(filterValues).filter(
                ([key]) => !fields.some((field) => field.source === key) && !(handlesAge && key === "age")
            )
        );
        setFilters(newValue ? { ...remaining, [source]: newValue } : remaining, displayedFilters);
        setAnchorEl(null);
    };

    return (
        <>
            <TextField
                label={label}
                value={text}
                size="small"
                margin="dense"
                onClick={open}
                onKeyDown={(event) => {
                    if (["Enter", " ", "ArrowDown"].includes(event.key)) {
                        event.preventDefault();
                        open(event);
                    }
                }}
                sx={{ width: `max(10em, ${text.length}ch + 60px)`, "& input": { cursor: "pointer" } }}
                slotProps={{
                    htmlInput: { readOnly: true, "aria-haspopup": "dialog" },
                    input: {
                        endAdornment: (
                            <InputAdornment position="end">
                                <CalendarMonthIcon fontSize="small" />
                            </InputAdornment>
                        ),
                    },
                }}
            />
            <Popover
                open={Boolean(anchorEl)}
                anchorEl={anchorEl}
                onClose={() => setAnchorEl(null)}
                anchorOrigin={{ vertical: "bottom", horizontal: "left" }}
            >
                <Stack spacing={2} sx={{ padding: 2, width: "22em" }}>
                    {fields.length > 1 && (
                        <ToggleButtonGroup
                            value={source}
                            exclusive
                            size="small"
                            fullWidth
                            onChange={(_, newSource) => newSource && setSource(newSource)}
                        >
                            {fields.map((field) => (
                                <ToggleButton key={field.source} value={field.source}>
                                    {field.label}
                                </ToggleButton>
                            ))}
                        </ToggleButtonGroup>
                    )}
                    <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap" }}>
                        {PRESETS.map((preset) => {
                            const selected = source === current.source && value === preset.token;
                            return (
                                <Chip
                                    key={preset.token}
                                    label={preset.token}
                                    size="small"
                                    color={selected ? "primary" : "default"}
                                    variant={selected ? "filled" : "outlined"}
                                    onClick={() => apply(preset.token)}
                                />
                            );
                        })}
                    </Stack>
                    <Stack direction="row" spacing={1}>
                        <TextField
                            type="date"
                            label="From"
                            size="small"
                            value={from}
                            onChange={(event) => setFrom(event.target.value)}
                            slotProps={{ inputLabel: { shrink: true }, htmlInput: { max: to || undefined } }}
                        />
                        <TextField
                            type="date"
                            label="To"
                            size="small"
                            value={to}
                            onChange={(event) => setTo(event.target.value)}
                            slotProps={{ inputLabel: { shrink: true }, htmlInput: { min: from || undefined } }}
                        />
                    </Stack>
                    <Stack direction="row" spacing={1} sx={{ justifyContent: "flex-end" }}>
                        <Button onClick={() => apply()}>Clear</Button>
                        <Button
                            variant="contained"
                            disabled={Boolean(from && to && from > to)}
                            onClick={() => apply(from || to ? from + ".." + to : undefined)}
                        >
                            Apply
                        </Button>
                    </Stack>
                </Stack>
            </Popover>
        </>
    );
};
