import AddIcon from "@mui/icons-material/Add";
import CloseIcon from "@mui/icons-material/Close";
import RemoveIcon from "@mui/icons-material/Remove";
import { Dialog, DialogContent, DialogTitle, Divider, IconButton, Paper, Stack } from "@mui/material";
import mermaid from "mermaid";
import { Fragment, MouseEvent, useEffect, useRef, useState } from "react";
import { Labeled, WrapperField, useTheme } from "react-admin";

import { getResolvedSettingTheme } from "../../access_control/users/functions";
import LabeledTextField from "../../commons/custom_fields/LabeledTextField";

mermaid.initialize({
    securityLevel: "strict",
    flowchart: {
        padding: 10,
    },
});

function resizeDependencyGraph(scale: number) {
    const svg = document.querySelector<SVGSVGElement>("#dependency-graph-in-dialog svg")!;
    const { width, height } = svg.getBoundingClientRect();
    svg.setAttribute("width", `${width * scale}`);
    svg.setAttribute("height", `${height * scale}`);
}

// Inline instead of an <img>, so the SVG can use the page's web fonts
const GraphSVG = () => {
    const svg = document.querySelector<SVGSVGElement>(".mermaid svg");
    if (svg == null) {
        return <Fragment />;
    }
    const graph = svg.cloneNode(true) as SVGSVGElement;
    // Mermaid limits the SVG to its natural width, but it shall fill the dialog
    graph.style.maxWidth = "none";
    return <div id="dependency-graph-in-dialog" ref={(element) => element?.replaceChildren(graph)} />;
};

const createMermaidGraph = (dependencies_str: string) => {
    const dependencies = dependencies_str.split("\n");
    if (dependencies.length == 0) {
        return "Error: No dependencies found";
    }
    if (dependencies.length > 500) {
        return "Error: Graph is too large, it has more than 500 dependencies";
    }
    const line_color = getResolvedSettingTheme() == "dark" ? "white" : "black";
    const primary_color = getResolvedSettingTheme() == "dark" ? "#0086B4" : "#C9F1FF";
    const primary_text_color = getResolvedSettingTheme() == "dark" ? "white" : "black";
    let mermaid_content =
        "---\n" +
        "  config:\n" +
        "    theme: base\n" +
        "    themeVariables:\n" +
        '      primaryColor: "'.concat(primary_color).concat('"\n') +
        '      primaryBorderColor: "'.concat(primary_color).concat('"\n') +
        "      primaryTextColor: ".concat(primary_text_color).concat("\n") +
        "      lineColor: ".concat(line_color).concat("\n") +
        '      dropShadow: ""\n' +
        "      useGradient: false\n" +
        "      fontFamily: Roboto\n" +
        "      fontSize: 14px\n" +
        "---\n" +
        "flowchart LR\n";

    // Map each component to its node id while parsing, a string replacement afterwards
    // would also match components whose name is a suffix of another component's name
    const component_ids = new Map<string, string>();
    const getNode = (component: string) => {
        let id = component_ids.get(component);
        if (id === undefined) {
            id = "id" + (component_ids.size + 1).toString();
            component_ids.set(component, id);
        }
        return id + '("' + component + '")';
    };

    for (const dependency of dependencies) {
        const components_list = dependency.split(" --> ");
        if (components_list.length != 2) {
            console.warn("Invalid dependency: " + dependency);
            continue;
        }
        if (components_list[0].trim() == "" || components_list[1].trim() == "") {
            console.warn("Invalid dependency: " + dependency);
            continue;
        }
        mermaid_content += "    " + getNode(components_list[0]) + " --> " + getNode(components_list[1]) + "\n";
    }

    return mermaid_content;
};

type ComponentShowProps = {
    dependencies: string;
};

const MermaidDependencies = ({ dependencies }: ComponentShowProps) => {
    const [open, setOpen] = useState(false);
    const [theme] = useTheme();
    const mermaidRef = useRef<HTMLAnchorElement>(null);
    const handleOpen = (event: MouseEvent<HTMLAnchorElement>) => {
        // the href is only there to make the graph focusable, "#" must not navigate to the root route
        event.preventDefault();
        // After a mouse click, the dialog must not give the focus back to the graph, Chrome would show a focus ring
        if (event.detail > 0) event.currentTarget.blur();
        setOpen(true);
    };
    const handleClose = (event: object, reason: string) => {
        if (reason && reason == "backdropClick") return;
        setOpen(false);
    };

    useEffect(() => {
        if (dependencies && mermaidRef.current) {
            const element = mermaidRef.current;
            element.removeAttribute("data-processed");
            element.textContent = createMermaidGraph(dependencies);
            mermaid.run({ nodes: [element] });
        }
    }, [dependencies, theme]);

    return (
        <Fragment>
            {!createMermaidGraph(dependencies).startsWith("Error") && (
                <Fragment>
                    <Labeled sx={{ width: "100%", marginTop: 2 }}>
                        <WrapperField label="Component dependency graph">
                            <a
                                href="#"
                                id="mermaid-dependencies"
                                ref={mermaidRef}
                                className="mermaid"
                                onClick={handleOpen}
                            >
                                {createMermaidGraph(dependencies)}
                            </a>
                        </WrapperField>
                    </Labeled>
                    <Dialog open={open} onClose={handleClose} fullScreen={true}>
                        <DialogTitle>
                            <Stack direction="column" spacing={2}>
                                <Stack
                                    direction="row"
                                    spacing={2}
                                    sx={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}
                                >
                                    Component dependency graph
                                    <IconButton
                                        sx={{ ml: "auto" }}
                                        onClick={(event) => handleClose(event, "closeButtonClick")}
                                    >
                                        <CloseIcon />
                                    </IconButton>
                                </Stack>
                                <Divider />
                            </Stack>
                        </DialogTitle>
                        <DialogContent>
                            <Paper sx={{ position: "absolute", right: 0, marginRight: 3 }}>
                                <IconButton onClick={() => resizeDependencyGraph(1.1)}>
                                    <AddIcon />
                                </IconButton>
                                <Divider />
                                <IconButton onClick={() => resizeDependencyGraph(0.9)}>
                                    <RemoveIcon />
                                </IconButton>
                            </Paper>
                            <GraphSVG />
                        </DialogContent>
                    </Dialog>
                </Fragment>
            )}
            {createMermaidGraph(dependencies).startsWith("Error") && (
                <Labeled sx={{ width: "100%", marginTop: 2 }}>
                    <LabeledTextField label="Component dependency graph" text={createMermaidGraph(dependencies)} />
                </Labeled>
            )}
        </Fragment>
    );
};

export default MermaidDependencies;
