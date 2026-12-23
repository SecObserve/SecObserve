import AccountTreeIcon from "@mui/icons-material/AccountTree";
import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import CloseIcon from "@mui/icons-material/Close";
import {
    Alert,
    Box,
    Button,
    CircularProgress,
    Dialog,
    DialogContent,
    DialogTitle,
    Divider,
    IconButton,
    Link,
    Stack,
    Tooltip,
    Typography,
} from "@mui/material";
import { useEffect, useState } from "react";
import { Form, Identifier, ReferenceInput, SortPayload, useGetList, useNotify } from "react-admin";

import { getResolvedSettingTheme } from "../../access_control/users/functions";
import SmallButton from "../../commons/custom_fields/SmallButton";
import { AutocompleteInputWide, getGraphColors } from "../../commons/layout/themes";
import { httpClient } from "../../commons/ra-data-django-rest-framework";
import { useBranchFilter } from "../../core/products/BranchFilterContext";
import { get_purl_type_name } from "../../core/types";
import { VulnerabilityCheck } from "../../import_observations/types";

type Tree = {
    incomplete: boolean;
    roots: string[];
    components: Record<string, { id: number | null; purl_types: string[]; dependencies: string[] }>;
};

type TreeNodeProps = {
    tree: Tree;
    name: string;
    ancestors: string[];
    initiallyOpen?: boolean;
};

const BOX_HEIGHT = 32;
const LINE_WIDTH = 24;

const TreeNode = ({ tree, name, ancestors, initiallyOpen = false }: TreeNodeProps) => {
    const [open, setOpen] = useState(initiallyOpen);
    const colors = getGraphColors(getResolvedSettingTheme());

    const { id, purl_types, dependencies } = tree.components[name]; // eslint-disable-line security/detect-object-injection
    const circular = ancestors.includes(name);
    const expandable = dependencies.length > 0 && !circular;
    const dependenciesText = `${dependencies.length} ${dependencies.length === 1 ? "dependency" : "dependencies"}`;

    return (
        // Aligned at the top, so that the box doesn't move when its dependencies are opened
        <Box component="li" sx={{ display: "flex", alignItems: "flex-start", paddingBottom: 1 }}>
            <Stack
                direction="row"
                spacing={1}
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
                }}
            >
                {id === null ? (
                    <Typography variant="body2">{name}</Typography>
                ) : (
                    <Link
                        variant="body2"
                        color="inherit"
                        underline="hover"
                        href={`#/license_components/${id}/show`}
                        target="_blank"
                        rel="noreferrer"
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
                            onClick={() => setOpen(!open)}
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
            {expandable && open && <TreeNodes tree={tree} names={dependencies} ancestors={[...ancestors, name]} />}
        </Box>
    );
};

type TreeNodesProps = {
    tree: Tree;
    names: string[];
    ancestors: string[];
};

const TreeNodes = ({ tree, names, ancestors }: TreeNodesProps) => {
    const line = `1px solid ${getGraphColors(getResolvedSettingTheme()).line}`;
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
    vulnerability_check_id: Identifier;
    onError: () => void;
};

const SBOMDependencyTree = ({ vulnerability_check_id, onError }: SBOMDependencyTreeProps) => {
    const [tree, setTree] = useState<Tree>();
    const notify = useNotify();

    useEffect(() => {
        // Another SBOM might have been selected or the dialog closed, before the response arrives
        let active = true;
        httpClient(
            window.__RUNTIME_CONFIG__.API_BASE_URL + `/vulnerability_checks/${vulnerability_check_id}/dependency_tree/`
        )
            .then((result) => active && setTree(result.json))
            .catch((error) => {
                if (active) {
                    onError();
                    notify(error?.message ?? "Error while loading the dependency tree", { type: "warning" });
                }
            });
        return () => {
            active = false;
        };
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [vulnerability_check_id]);

    if (!tree) {
        return <CircularProgress />;
    }

    return (
        <>
            {tree.incomplete && (
                <Alert severity="warning" sx={{ marginBottom: 2 }}>
                    Some dependencies are missing, because the SBOM was imported with an older version of SecObserve.
                    Upload the SBOM again to get the complete tree.
                </Alert>
            )}
            <TreeNodes tree={tree} names={tree.roots} ancestors={[]} />
        </>
    );
};

type DependencyTreeProps = {
    product: any;
};

const DependencyTree = ({ product }: DependencyTreeProps) => {
    const [open, setOpen] = useState(false);
    const [vulnerabilityCheckId, setVulnerabilityCheckId] = useState<Identifier>();
    const { licensesBranch } = useBranchFilter();

    // Every vulnerability check with license components is an uploaded SBOM
    const filter = { product: product.id, branch: licensesBranch, for_license_components: true };
    const sort: SortPayload = { field: "last_import", order: "DESC" };
    const { data, total } = useGetList<VulnerabilityCheck>("vulnerability_checks", {
        pagination: { page: 1, perPage: 1 },
        filter,
        sort,
    });

    const handleOpen = () => {
        setVulnerabilityCheckId(data?.[0]?.id);
        setOpen(true);
    };
    const handleClose = () => setOpen(false);

    return (
        <>
            <SmallButton title="Dependency tree" icon={<AccountTreeIcon />} onClick={handleOpen} disabled={!total} />
            <Dialog open={open} onClose={handleClose} fullScreen aria-labelledby="dependency-tree-title">
                <DialogTitle component="div">
                    <Stack
                        direction="row"
                        spacing={4}
                        sx={{ alignItems: "center", justifyContent: "space-between", marginBottom: 2 }}
                    >
                        <Stack direction="row" spacing={4} sx={{ alignItems: "center" }}>
                            <span id="dependency-tree-title">Dependency tree</span>
                            {/* No dropdown without a choice */}
                            {data && total === 1 ? (
                                <Typography>{sbomName(data[0])}</Typography>
                            ) : (
                                <Form record={{}} defaultValues={{ vulnerability_check: vulnerabilityCheckId }}>
                                    <ReferenceInput
                                        source="vulnerability_check"
                                        reference="vulnerability_checks"
                                        filter={filter}
                                        sort={sort}
                                    >
                                        <AutocompleteInputWide
                                            label="SBOM"
                                            optionText={sbomName}
                                            onChange={setVulnerabilityCheckId}
                                            helperText={false}
                                        />
                                    </ReferenceInput>
                                </Form>
                            )}
                        </Stack>
                        <IconButton aria-label="Close" onClick={handleClose}>
                            <CloseIcon />
                        </IconButton>
                    </Stack>
                    <Divider />
                </DialogTitle>
                <DialogContent>
                    {vulnerabilityCheckId && (
                        <SBOMDependencyTree
                            key={vulnerabilityCheckId}
                            vulnerability_check_id={vulnerabilityCheckId}
                            onError={handleClose}
                        />
                    )}
                </DialogContent>
            </Dialog>
        </>
    );
};

const sbomName = (vulnerability_check: VulnerabilityCheck) =>
    [vulnerability_check.branch_name, vulnerability_check.service_name, vulnerability_check.filename]
        .filter(Boolean)
        .join(" / ");

export default DependencyTree;
