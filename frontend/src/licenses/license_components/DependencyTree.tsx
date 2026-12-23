import AccountTreeIcon from "@mui/icons-material/AccountTree";
import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { Alert, Box, Button, CircularProgress, Link, Paper, Stack, Tooltip, Typography, useTheme } from "@mui/material";
import { useEffect, useState } from "react";
import { Form, Labeled, RecordContextProvider, ReferenceInput, SortPayload, useGetList } from "react-admin";
import { Link as RouterLink, useNavigate, useParams } from "react-router-dom";

import { ProductReferenceField } from "../../commons/custom_fields/ProductReferenceField";
import { AutocompleteInputWide, getGraphColors } from "../../commons/layout/themes";
import { httpClient } from "../../commons/ra-data-django-rest-framework";
import { get_purl_type_name } from "../../core/types";
import { VulnerabilityCheck } from "../../import_observations/types";
import DependencyTreeViewport, { TreeState } from "./DependencyTreeViewport";

type Tree = {
    incomplete: boolean;
    roots: string[];
    components: Record<string, { id: number | null; purl_types: string[]; dependencies: string[] }>;
};

// shortcut: only kept in memory to return to the same tree, use the store if it shall survive a reload of the browser
const treeStates = new Map<string, TreeState>();

const getTreeState = (vulnerability_check_id: string) => {
    let state = treeStates.get(vulnerability_check_id);
    if (!state) {
        state = { open: new Map(), zoom: 1 };
        treeStates.set(vulnerability_check_id, state);
    }
    return state;
};

type TreeNodeProps = {
    tree: Tree;
    state: TreeState;
    name: string;
    ancestors: string[];
    initiallyOpen?: boolean;
};

const BOX_HEIGHT = 32;
const LINE_WIDTH = 24;

const TreeNode = ({ tree, state, name, ancestors, initiallyOpen = false }: TreeNodeProps) => {
    const path = [...ancestors, name].join("\n");
    const [open, setOpen] = useState(state.open.get(path) ?? initiallyOpen);
    const colors = getGraphColors(useTheme().palette.mode);

    const { id, purl_types, dependencies } = tree.components[name]; // eslint-disable-line security/detect-object-injection
    const circular = ancestors.includes(name);
    const expandable = dependencies.length > 0 && !circular;
    const dependenciesText = `${dependencies.length} ${dependencies.length === 1 ? "dependency" : "dependencies"}`;

    const handleToggle = () => {
        state.open.set(path, !open);
        setOpen(!open);
    };

    return (
        // Aligned at the top, so that the box doesn't move when its dependencies are opened
        <Box component="li" data-path={path} sx={{ display: "flex", alignItems: "flex-start", paddingBottom: 1 }}>
            <Stack
                direction="row"
                spacing={1}
                role="group"
                aria-label={name}
                // Focused with the arrow keys, see DependencyTreeViewport
                tabIndex={-1}
                sx={{
                    alignItems: "center",
                    flexShrink: 0,
                    height: BOX_HEIGHT,
                    paddingLeft: 1.5,
                    paddingRight: expandable ? 0 : 1.5,
                    borderRadius: 1,
                    border: `1px ${circular ? "dashed" : "solid"} ${circular ? colors.line : colors.box}`,
                    backgroundColor: colors.box,
                    color: colors.text,
                    whiteSpace: "nowrap",
                    "&:focus-visible": { outline: `2px solid ${colors.line}`, outlineOffset: 2 },
                }}
            >
                {id === null ? (
                    <Typography variant="body2">{name}</Typography>
                ) : (
                    <Link
                        variant="body2"
                        color="inherit"
                        underline="hover"
                        component={RouterLink}
                        to={`/license_components/${id}/show`}
                        draggable={false}
                    >
                        {name}
                    </Link>
                )}
                {purl_types.length > 0 && (
                    <Tooltip title={purl_types.map(get_purl_type_name).join(", ")}>
                        <Typography variant="caption" sx={{ color: colors.mutedText }}>
                            {purl_types.join(", ")}
                        </Typography>
                    </Tooltip>
                )}
                {circular && (
                    <Typography variant="body2" sx={{ fontStyle: "italic" }}>
                        circular
                    </Typography>
                )}
                {expandable && (
                    <Tooltip title={`${open ? "Hide" : "Show"} ${dependenciesText}`}>
                        <Button
                            color="inherit"
                            size="small"
                            aria-expanded={open}
                            aria-label={`${name}, ${dependenciesText}`}
                            onClick={handleToggle}
                            endIcon={open ? <ChevronLeftIcon /> : <ChevronRightIcon />}
                            sx={{
                                alignSelf: "stretch",
                                minWidth: 0,
                                paddingX: 1,
                                paddingY: 0,
                                borderRadius: 1,
                                // Contrast to the box, to be distinguishable from the link to the component
                                backgroundColor: colors.button,
                                "&:hover": { backgroundColor: colors.buttonHover },
                                "&.Mui-focusVisible": { outline: `2px solid ${colors.line}` },
                                "& .MuiButton-endIcon": { marginLeft: 0.25, marginRight: -0.5 },
                            }}
                        >
                            {dependencies.length}
                        </Button>
                    </Tooltip>
                )}
            </Stack>
            {/* Only rendered when open, because shared dependencies are repeated below every parent */}
            {expandable && open && (
                <TreeNodes tree={tree} state={state} names={dependencies} ancestors={[...ancestors, name]} />
            )}
        </Box>
    );
};

type TreeNodesProps = {
    tree: Tree;
    state: TreeState;
    names: string[];
    ancestors: string[];
};

const TreeNodes = ({ tree, state, names, ancestors }: TreeNodesProps) => {
    const line = `1px solid ${getGraphColors(useTheme().palette.mode).line}`;
    const horizontalLine = {
        content: '""',
        position: "absolute",
        left: 0,
        top: BOX_HEIGHT / 2,
        width: LINE_WIDTH,
        borderTop: line,
    };

    return (
        <Box
            component="ul"
            sx={{
                listStyle: "none",
                margin: 0,
                padding: 0,
                // The components of the first level have no parent they could be connected with
                ...(ancestors.length > 0 && {
                    position: "relative",
                    paddingLeft: `${LINE_WIDTH}px`,
                    // From the parent to the vertical line
                    "&::before": horizontalLine,
                    "& > li": { position: "relative", paddingLeft: `${LINE_WIDTH}px` },
                    // From the vertical line to the dependency
                    "& > li::before": horizontalLine,
                    // The vertical line, from the first to the last dependency
                    "& > li::after": {
                        content: '""',
                        position: "absolute",
                        left: 0,
                        top: 0,
                        bottom: 0,
                        borderLeft: line,
                    },
                    "& > li:first-of-type::after": { top: BOX_HEIGHT / 2 },
                    "& > li:last-of-type::after": { bottom: "auto", height: BOX_HEIGHT / 2 },
                    "& > li:only-of-type::after": { display: "none" },
                }),
            }}
        >
            {names.map((name) => (
                <TreeNode
                    key={name}
                    tree={tree}
                    state={state}
                    name={name}
                    ancestors={ancestors}
                    initiallyOpen={ancestors.length === 0 && isOnlyRootWithDependencies(tree, name)}
                />
            ))}
        </Box>
    );
};

// The roots with dependencies come first
const isOnlyRootWithDependencies = (tree: Tree, name: string) =>
    name === tree.roots[0] && !tree.components[tree.roots[1]]?.dependencies.length;

type SBOMDependencyTreeProps = {
    vulnerability_check_id: string;
};

const SBOMDependencyTree = ({ vulnerability_check_id }: SBOMDependencyTreeProps) => {
    const [tree, setTree] = useState<Tree>();
    const [error, setError] = useState<string>();

    useEffect(() => {
        // Another SBOM might have been selected or the page left, before the response arrives
        let active = true;
        httpClient(
            window.__RUNTIME_CONFIG__.API_BASE_URL + `/vulnerability_checks/${vulnerability_check_id}/dependency_tree/`
        )
            .then((result) => active && setTree(result.json))
            .catch((error) => active && setError(error?.message ?? "Error while loading the dependency tree"));
        return () => {
            active = false;
        };
    }, [vulnerability_check_id]);

    if (error) {
        return <Alert severity="error">{error}</Alert>;
    }
    if (!tree) {
        return <CircularProgress sx={{ margin: 2 }} />;
    }

    const state = getTreeState(vulnerability_check_id);
    return (
        <>
            {tree.incomplete && (
                <Alert severity="warning">
                    Some dependencies are missing. If the SBOM was imported before release 1.72.0, upload it again to
                    get the complete tree. Otherwise a component has too many direct dependents to store all of them.
                </Alert>
            )}
            <DependencyTreeViewport state={state}>
                <TreeNodes tree={tree} state={state} names={tree.roots} ancestors={[]} />
            </DependencyTreeViewport>
        </>
    );
};

const DependencyTree = () => {
    const { id, vulnerability_check_id } = useParams() as { id: string; vulnerability_check_id: string };
    const navigate = useNavigate();

    // Every vulnerability check with license components is an uploaded SBOM
    const filter = { product: id, for_license_components: true };
    const sort: SortPayload = { field: "branch_name", order: "ASC" };
    const { data, total } = useGetList<VulnerabilityCheck>("vulnerability_checks", {
        pagination: { page: 1, perPage: 1 },
        filter,
        sort,
    });

    // An old URL can belong to an SBOM that has no components anymore, then the only one in the list is another one
    const isOnlySBOM = total === 1 && data?.[0].id === Number(vulnerability_check_id);

    return (
        <>
            <Paper sx={{ padding: 2, marginTop: 2 }}>
                <Stack direction="row" spacing={4} sx={{ alignItems: "center" }}>
                    <Typography variant="h6" component="h2" sx={{ alignItems: "center", display: "flex" }}>
                        <AccountTreeIcon />
                        &nbsp;&nbsp;Dependency tree
                    </Typography>
                    <RecordContextProvider value={{ id, product: Number(id) }}>
                        <Labeled label="Product">
                            <ProductReferenceField link={() => `/products/${id}/show/licenses`} />
                        </Labeled>
                    </RecordContextProvider>
                    {/* No dropdown without a choice */}
                    {isOnlySBOM && <Typography>{sbomName(data[0])}</Typography>}
                    {Boolean(total) && !isOnlySBOM && (
                        // The key shows the right SBOM after navigating back
                        <Form
                            key={vulnerability_check_id}
                            record={{}}
                            defaultValues={{ vulnerability_check: Number(vulnerability_check_id) }}
                        >
                            <ReferenceInput
                                source="vulnerability_check"
                                reference="vulnerability_checks"
                                filter={filter}
                                sort={sort}
                            >
                                <AutocompleteInputWide
                                    label="SBOM"
                                    optionText={sbomName}
                                    onChange={(value) => value && navigate(`/products/${id}/dependency_tree/${value}`)}
                                    helperText={false}
                                />
                            </ReferenceInput>
                        </Form>
                    )}
                </Stack>
            </Paper>
            <Paper sx={{ marginTop: 2 }}>
                <SBOMDependencyTree key={vulnerability_check_id} vulnerability_check_id={vulnerability_check_id} />
            </Paper>
        </>
    );
};

const sbomName = (vulnerability_check: VulnerabilityCheck) =>
    [vulnerability_check.branch_name, vulnerability_check.service_name, vulnerability_check.filename]
        .filter(Boolean)
        .join(" / ");

export default DependencyTree;
