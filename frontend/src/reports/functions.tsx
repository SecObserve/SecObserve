import KeyboardArrowDownIcon from "@mui/icons-material/KeyboardArrowDown";
import KeyboardArrowLeftIcon from "@mui/icons-material/KeyboardArrowLeft";
import KeyboardArrowRightIcon from "@mui/icons-material/KeyboardArrowRight";
import KeyboardArrowUpIcon from "@mui/icons-material/KeyboardArrowUp";
import KeyboardDoubleArrowDownIcon from "@mui/icons-material/KeyboardDoubleArrowDown";
import KeyboardDoubleArrowLeftIcon from "@mui/icons-material/KeyboardDoubleArrowLeft";
import KeyboardDoubleArrowRightIcon from "@mui/icons-material/KeyboardDoubleArrowRight";
import KeyboardDoubleArrowUpIcon from "@mui/icons-material/KeyboardDoubleArrowUp";
import SearchIcon from "@mui/icons-material/Search";
import {
    Box,
    Button,
    FormHelperText,
    InputAdornment,
    List,
    ListItemButton,
    ListItemText,
    MenuItem,
    Paper,
    Stack,
    SxProps,
    TextField,
    Theme,
    Tooltip,
    Typography,
} from "@mui/material";
import queryString from "query-string";
import { MouseEvent, ReactNode, useEffect, useState } from "react";
import {
    FunctionField,
    Identifier,
    Labeled,
    RaRecord,
    SelectInput,
    TextInput,
    useGetList,
    useGetMany,
    useGetOne,
    useInput,
    useNotify,
    useRecordContext,
} from "react-admin";
import { useFormContext, useWatch } from "react-hook-form";
import { NavigateFunction } from "react-router-dom";

import { validate_required, validate_required_255 } from "../commons/custom_validators";
import { format_date_time, getUserOptionText } from "../commons/functions";
import { AutocompleteArrayInputWide } from "../commons/layout/themes";
import { httpClient } from "../commons/ra-data-django-rest-framework";

export const REPORT_ENTITY_OBSERVATIONS = "observations";
export const REPORT_ENTITY_LICENSE_COMPONENTS = "license_components";

export const REPORT_ENTITY_CHOICES = [
    { id: REPORT_ENTITY_OBSERVATIONS, name: "Observations" },
    { id: REPORT_ENTITY_LICENSE_COMPONENTS, name: "License components" },
];

export const REPORT_FORMAT_CHOICES = [
    { id: "Excel", name: "Excel" },
    { id: "CSV", name: "CSV" },
];

// Opens the create page with the filters and sort order of the current list
export const saveAsReport = (navigate: NavigateFunction, entity: string, query: string) => {
    navigate("/reports/create", { state: { record: { entity, query, format: "Excel", columns: [] } } });
};

// Shown first and with their names, in this order
const REFERENCES = [
    { key: "product", label: "Product", resource: "products" },
    { key: "product_group", label: "Product group", resource: "product_groups" },
    { key: "branch", label: "Branch / Version", resource: "branches" },
    { key: "origin_service", label: "Service", resource: "services" },
];

const ISO_DATE_TIME = /^\d{4}-\d{2}-\d{2}T/;

const keyLabel = (key: string) => key.charAt(0).toUpperCase() + key.slice(1).replaceAll("_", " ");

const formatValue = (value: string | null) =>
    value && ISO_DATE_TIME.test(value) ? format_date_time(value) : (value ?? "");

// Not aggregated: one object the user may not see would fail the whole batch and hide all names.
// The API answers 404 for objects the user may not see, the id is not shown either.
const ReferenceName = ({ resource, id }: { resource: string; id: Identifier }) => {
    const { data, isPending, isError } = useGetOne(resource, { id });
    if (isError) {
        return <>Not found or no permission</>;
    }
    return <>{isPending ? "" : data?.name}</>;
};

const FilterLines = ({ query, limit }: { query: string; limit?: number }) => {
    const params = queryString.parse(query);
    const others = Object.entries(params)
        .filter(([key]) => key !== "ordering" && !REFERENCES.some((reference) => reference.key === key))
        .sort(([a], [b]) => a.localeCompare(b));

    const lines = [
        ...REFERENCES.filter((reference) => typeof params[reference.key] === "string").map((reference) => (
            <div key={reference.key}>
                <strong>{reference.label}:</strong>{" "}
                <ReferenceName resource={reference.resource} id={params[reference.key] as string} />
            </div>
        )),
        ...others.map(([key, value]) => (
            <div key={key}>
                <strong>{keyLabel(key)}:</strong> {[value].flat().map(formatValue).join(", ")}
            </div>
        )),
    ];

    if (limit !== undefined && lines.length > limit) {
        return (
            <Tooltip title={<>{lines}</>}>
                <div>
                    {lines.slice(0, limit - 1)}
                    <div>...</div>
                </div>
            </Tooltip>
        );
    }
    return <>{lines}</>;
};

export const renderFilters = (record: RaRecord) => <FilterLines query={record.query ?? ""} />;

export const renderFiltersShort = (record: RaRecord) => <FilterLines query={record.query ?? ""} limit={4} />;

export const renderSortOrder = (record: RaRecord) => {
    const ordering = queryString.parse(record.query ?? "").ordering;
    if (typeof ordering !== "string") {
        return "";
    }
    return keyLabel(ordering.replace(/^-/, "")) + (ordering.startsWith("-") ? ", descending" : ", ascending");
};

type Column = { field: string; header: string };

// The default highlight of a selected line is too faint to see which column the buttons act on
const selectedLine: SxProps<Theme> = {
    // Shift+click and double-click would otherwise highlight the text
    userSelect: "none",
    "&.Mui-selected, &.Mui-selected:hover": { backgroundColor: "primary.main", color: "primary.contrastText" },
};

// A selected column changes places with an unselected one before it, so a block of selected columns moves together
const moveUp = (columns: string[], selection: string[]) =>
    columns.reduce<string[]>((result, column) => {
        const previous = result.at(-1);
        if (selection.includes(column) && previous !== undefined && !selection.includes(previous)) {
            return [...result.slice(0, -1), column, previous];
        }
        return [...result, column];
    }, []);

const moveDown = (columns: string[], selection: string[]) => moveUp([...columns].reverse(), selection).reverse();

const moveToTop = (columns: string[], selection: string[]) => [
    ...columns.filter((column) => selection.includes(column)),
    ...columns.filter((column) => !selection.includes(column)),
];

const moveToBottom = (columns: string[], selection: string[]) => [
    ...columns.filter((column) => !selection.includes(column)),
    ...columns.filter((column) => selection.includes(column)),
];

// Click selects one line, Ctrl/Cmd+click toggles a line, Shift+click selects the range from the last clicked line
const useSelection = (items: string[]) => {
    const [selection, setSelection] = useState<string[]>([]);
    const [anchor, setAnchor] = useState<string | null>(null);

    const click = (event: MouseEvent, item: string) => {
        if (event.shiftKey && anchor !== null && items.includes(anchor)) {
            const [from, to] = [items.indexOf(anchor), items.indexOf(item)].sort((a, b) => a - b);
            setSelection(items.slice(from, to + 1));
            return;
        }
        if (event.ctrlKey || event.metaKey) {
            setSelection(selection.includes(item) ? selection.filter((other) => other !== item) : [...selection, item]);
        } else {
            setSelection([item]);
        }
        setAnchor(item);
    };

    return {
        // Searching and moving change the list, lines that are gone are not selected anymore
        selection: selection.filter((item) => items.includes(item)),
        click,
        clear: () => setSelection([]),
    };
};

const ColumnList = ({ title, header, children }: { title: string; header?: ReactNode; children: ReactNode }) => (
    <Box sx={{ width: "22em" }}>
        <Typography variant="subtitle2">{title}</Typography>
        <Paper variant="outlined" sx={{ height: "24em", display: "flex", flexDirection: "column" }}>
            {header}
            <List dense sx={{ flex: 1, overflow: "auto" }}>
                {children}
            </List>
        </Paper>
    </Box>
);

const ColumnButton = ({
    label,
    icon,
    disabled,
    onClick,
}: {
    label: string;
    icon: ReactNode;
    disabled: boolean;
    onClick: () => void;
}) => (
    <Button aria-label={label} variant="outlined" disabled={disabled} onClick={onClick} sx={{ minWidth: 0 }}>
        {icon}
    </Button>
);

const ColumnButtons = ({ children }: { children: ReactNode }) => (
    <Stack spacing={1} sx={{ justifyContent: "center" }}>
        {children}
    </Stack>
);

export const useColumnChoices = (entity: string | undefined) => {
    const [choices, setChoices] = useState<Column[]>([]);
    const notify = useNotify();

    useEffect(() => {
        if (!entity) {
            setChoices([]);
            return;
        }
        httpClient(window.__RUNTIME_CONFIG__.API_BASE_URL + "/reports/columns/?entity=" + entity)
            .then((response) => setChoices(response.json))
            .catch((error) => notify(error.message, { type: "warning" }));
    }, [entity, notify]);

    return choices;
};

// Only users with permission for the product or product group of the filters, the backend checks it again
const SharedWithInput = ({
    query,
    source,
    endpoint,
    resource,
    apiResource,
    label,
    optionText,
    helperText,
}: {
    query: string;
    source: string;
    endpoint: string;
    resource: string;
    apiResource: string;
    label: string;
    optionText: string | ((record: RaRecord) => string);
    helperText: string;
}) => {
    const [choices, setChoices] = useState<RaRecord[]>([]);
    const notify = useNotify();
    // Shares that lost their permission are not in the choices, without them they could not be seen or removed
    const defaultValues = useFormContext().formState.defaultValues;
    const initialIds: Identifier[] = defaultValues?.[source] ?? []; // eslint-disable-line security/detect-object-injection
    const { data: initialRecords } = useGetMany(resource, { ids: initialIds }, { meta: { api_resource: apiResource } });
    const allChoices = [
        ...choices,
        ...(initialRecords ?? []).filter((record) => !choices.some((choice) => choice.id === record.id)),
    ];

    useEffect(() => {
        httpClient(
            window.__RUNTIME_CONFIG__.API_BASE_URL + `/reports/${endpoint}/?query=` + encodeURIComponent(query ?? "")
        )
            .then((response) => setChoices(response.json))
            .catch((error) => notify(error.message, { type: "warning" }));
    }, [query, endpoint, notify]);

    return (
        <AutocompleteArrayInputWide
            source={source}
            label={label}
            choices={allChoices}
            optionText={optionText}
            helperText={helperText}
        />
    );
};

const ColumnsInput = () => {
    const entity = useWatch({ name: "entity" });
    const choices = useColumnChoices(entity);
    // Not a form input, so the search text is not saved with the report
    const [search, setSearch] = useState("");
    const { field } = useInput({ source: "columns" });
    // An empty input is "" in react-admin, not an empty array
    const selected: string[] = Array.isArray(field.value) ? field.value : [];
    // Other reports of the same entity serve as templates for the columns
    const recordId = useRecordContext()?.id;
    const { data: reports } = useGetList(
        "reports",
        {
            filter: { entity },
            sort: { field: "name", order: "ASC" },
            pagination: { page: 1, perPage: 1000 },
        },
        { enabled: !!entity }
    );
    const templates = (reports ?? []).filter((report) => report.id !== recordId && report.columns?.length > 0);

    const available = choices.filter(
        (choice) => !selected.includes(choice.field) && choice.header.toLowerCase().includes(search.toLowerCase())
    );
    const header = (column: string) => choices.find((choice) => choice.field === column)?.header ?? column;
    const availableFields = available.map((choice) => choice.field);
    const availableSelection = useSelection(availableFields);
    const selectedSelection = useSelection(selected);
    const marked = selectedSelection.selection;
    // Also true without selection, which disables the move buttons
    const isAtTop = selected.slice(0, marked.length).every((column) => marked.includes(column));
    const isAtBottom = selected.slice(selected.length - marked.length).every((column) => marked.includes(column));

    const add = () => {
        field.onChange([
            ...selected,
            ...availableFields.filter((column) => availableSelection.selection.includes(column)),
        ]);
        availableSelection.clear();
    };
    const remove = () => {
        field.onChange(selected.filter((column) => !marked.includes(column)));
        selectedSelection.clear();
    };
    const move = (moveColumns: (columns: string[], selection: string[]) => string[]) =>
        field.onChange(moveColumns(selected, marked));

    return (
        <Box sx={{ marginBottom: 2 }}>
            {templates.length > 0 && (
                <TextField
                    select
                    size="small"
                    label="Copy columns from report"
                    // Not a form input, only copies the columns into the selection
                    value=""
                    onChange={(event) =>
                        field.onChange(templates.find((report) => report.id === Number(event.target.value))?.columns)
                    }
                    sx={{ width: "22em", marginBottom: 2 }}
                >
                    {templates.map((report) => (
                        <MenuItem key={report.id} value={report.id}>
                            {report.name}
                        </MenuItem>
                    ))}
                </TextField>
            )}
            <Stack direction="row" spacing={2}>
                <ColumnList
                    title="Available columns"
                    header={
                        <TextField
                            size="small"
                            placeholder="Search"
                            value={search}
                            onChange={(event) => setSearch(event.target.value)}
                            sx={{ margin: 1 }}
                            slotProps={{
                                input: {
                                    startAdornment: (
                                        <InputAdornment position="start">
                                            <SearchIcon fontSize="small" />
                                        </InputAdornment>
                                    ),
                                },
                            }}
                        />
                    }
                >
                    {available.map((choice) => (
                        <ListItemButton
                            key={choice.field}
                            selected={availableSelection.selection.includes(choice.field)}
                            sx={selectedLine}
                            onClick={(event) => availableSelection.click(event, choice.field)}
                            onDoubleClick={() => field.onChange([...selected, choice.field])}
                        >
                            <ListItemText primary={choice.header} />
                        </ListItemButton>
                    ))}
                </ColumnList>
                <ColumnButtons>
                    <ColumnButton
                        label="Add all"
                        icon={<KeyboardDoubleArrowRightIcon />}
                        disabled={available.length === 0}
                        onClick={() => field.onChange([...selected, ...available.map((choice) => choice.field)])}
                    />
                    <ColumnButton
                        label="Add"
                        icon={<KeyboardArrowRightIcon />}
                        disabled={availableSelection.selection.length === 0}
                        onClick={add}
                    />
                    <ColumnButton
                        label="Remove"
                        icon={<KeyboardArrowLeftIcon />}
                        disabled={marked.length === 0}
                        onClick={remove}
                    />
                    <ColumnButton
                        label="Remove all"
                        icon={<KeyboardDoubleArrowLeftIcon />}
                        disabled={selected.length === 0}
                        onClick={() => field.onChange([])}
                    />
                </ColumnButtons>
                <ColumnList title="Selected columns">
                    {selected.map((column) => (
                        <ListItemButton
                            key={column}
                            selected={marked.includes(column)}
                            sx={selectedLine}
                            onClick={(event) => selectedSelection.click(event, column)}
                            onDoubleClick={() => field.onChange(selected.filter((other) => other !== column))}
                        >
                            <ListItemText primary={header(column)} />
                        </ListItemButton>
                    ))}
                </ColumnList>
                <ColumnButtons>
                    <ColumnButton
                        label="Move to top"
                        icon={<KeyboardDoubleArrowUpIcon />}
                        disabled={isAtTop}
                        onClick={() => move(moveToTop)}
                    />
                    <ColumnButton
                        label="Move up"
                        icon={<KeyboardArrowUpIcon />}
                        disabled={isAtTop}
                        onClick={() => move(moveUp)}
                    />
                    <ColumnButton
                        label="Move down"
                        icon={<KeyboardArrowDownIcon />}
                        disabled={isAtBottom}
                        onClick={() => move(moveDown)}
                    />
                    <ColumnButton
                        label="Move to bottom"
                        icon={<KeyboardDoubleArrowDownIcon />}
                        disabled={isAtBottom}
                        onClick={() => move(moveToBottom)}
                    />
                </ColumnButtons>
            </Stack>
            <FormHelperText>All columns are exported when none is selected</FormHelperText>
        </Box>
    );
};

export const ReportFields = () => {
    // Create has the record of the list only in the form values, not in the record context
    const record = { id: "", query: useWatch({ name: "query" }) };

    return (
        <>
            <TextInput source="name" validate={validate_required_255} sx={{ width: "40em" }} />
            <SelectInput source="entity" choices={REPORT_ENTITY_CHOICES} validate={validate_required} readOnly />
            <SelectInput source="format" choices={REPORT_FORMAT_CHOICES} validate={validate_required} />
            <Labeled label="Filters" sx={{ marginBottom: 1 }}>
                <FunctionField record={record} render={renderFilters} />
            </Labeled>
            <Labeled label="Sort order" sx={{ marginBottom: 2 }}>
                <FunctionField record={record} render={renderSortOrder} />
            </Labeled>
            <ColumnsInput />
            <SharedWithInput
                query={record.query}
                source="shared_with"
                endpoint="share_users"
                resource="users"
                apiResource="user_names"
                label="Shared with users"
                optionText={getUserOptionText}
                helperText="Users who can see and run the report"
            />
            <SharedWithInput
                query={record.query}
                source="shared_with_authorization_groups"
                endpoint="share_authorization_groups"
                resource="authorization_groups"
                apiResource="authorization_group_names"
                label="Shared with authorization groups"
                optionText="name"
                helperText="Members of these authorization groups can see and run the report"
            />
        </>
    );
};
