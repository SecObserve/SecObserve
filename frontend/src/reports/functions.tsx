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
    Paper,
    Stack,
    SxProps,
    TextField,
    Theme,
    Tooltip,
    Typography,
} from "@mui/material";
import { MouseEvent, ReactNode, useEffect, useState } from "react";
import { SelectInput, TextInput, useInput, useNotify } from "react-admin";
import { useWatch } from "react-hook-form";
import { NavigateFunction } from "react-router-dom";

import { validate_required, validate_required_255 } from "../commons/custom_validators";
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
    <Tooltip title={label}>
        {/* A disabled button fires no events, the span keeps the tooltip working */}
        <span>
            <Button aria-label={label} variant="outlined" disabled={disabled} onClick={onClick} sx={{ minWidth: 0 }}>
                {icon}
            </Button>
        </span>
    </Tooltip>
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

const ColumnsInput = () => {
    const entity = useWatch({ name: "entity" });
    const choices = useColumnChoices(entity);
    // Not a form input, so the search text is not saved with the report
    const [search, setSearch] = useState("");
    const { field } = useInput({ source: "columns" });
    // An empty input is "" in react-admin, not an empty array
    const selected: string[] = Array.isArray(field.value) ? field.value : [];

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

export const ReportFields = () => (
    <>
        <TextInput source="name" validate={validate_required_255} sx={{ width: "40em" }} />
        <SelectInput source="entity" choices={REPORT_ENTITY_CHOICES} validate={validate_required} readOnly />
        <SelectInput source="format" choices={REPORT_FORMAT_CHOICES} validate={validate_required} />
        <TextInput
            source="query"
            label="Filters and sort order"
            helperText="Taken from the list the report was saved from"
            multiline
            readOnly
            sx={{ width: "40em" }}
        />
        <ColumnsInput />
    </>
);
