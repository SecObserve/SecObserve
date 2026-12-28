import AddIcon from "@mui/icons-material/Add";
import RemoveIcon from "@mui/icons-material/Remove";
import RestartAltIcon from "@mui/icons-material/RestartAlt";
import { Box, Divider, IconButton, Paper } from "@mui/material";
import {
    FocusEvent,
    KeyboardEvent,
    PointerEvent,
    ReactNode,
    useEffect,
    useLayoutEffect,
    useRef,
    useState,
} from "react";

export type TreeState = {
    // The keys are the paths from the root to the component
    open: Map<string, boolean>;
    focused?: string;
    zoom: number;
};

const MIN_ZOOM = 0.3;
const MAX_ZOOM = 2;
// Smaller movements of the mouse are still a click
const DRAG_THRESHOLD = 5;

const getItem = (target: EventTarget) => (target as Element).closest<HTMLElement>("li");

const getBox = (item: Element | null | undefined) => item?.firstElementChild as HTMLElement | null | undefined;

// The next component on the same level, otherwise the next one of the closest parent that has one
const getNeighbour = (item: Element, getSibling: (item: Element) => Element | null) => {
    for (let current: Element | null | undefined = item; current; current = current.parentElement?.closest("li")) {
        const sibling = getSibling(current);
        if (sibling) {
            return sibling;
        }
    }
    return null;
};

const handleKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    const item = getItem(event.target);
    const box = getBox(item);
    if (!item || !box || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) {
        return;
    }

    const button = box.querySelector("button");
    const open = button?.getAttribute("aria-expanded") === "true";
    switch (event.key) {
        case "ArrowDown":
            getBox(getNeighbour(item, (element) => element.nextElementSibling))?.focus();
            break;
        case "ArrowUp":
            getBox(getNeighbour(item, (element) => element.previousElementSibling))?.focus();
            break;
        case "ArrowRight":
            if (open) {
                getBox(item.querySelector("li"))?.focus();
            } else {
                button?.click();
            }
            break;
        case "ArrowLeft":
            if (open) {
                button?.click();
            } else {
                getBox(item.parentElement?.closest("li"))?.focus();
            }
            break;
        case "Enter":
            // The link and the button handle it themselves
            if (event.target !== box) {
                return;
            }
            box.querySelector("a")?.click();
            break;
        default:
            return;
    }
    // Don't scroll in addition
    event.preventDefault();
};

type DependencyTreeViewportProps = {
    state: TreeState;
    children: ReactNode;
};

const DependencyTreeViewport = ({ state, children }: DependencyTreeViewportProps) => {
    const viewportRef = useRef<HTMLDivElement>(null);
    const dragRef = useRef<{ x: number; y: number; left: number; top: number } | null>(null);
    const [zoom, setZoom] = useState(state.zoom);
    const centeredZoomRef = useRef(zoom);

    useEffect(() => {
        const items = Array.from(viewportRef.current!.querySelectorAll<HTMLElement>("li"));
        getBox(items.find((item) => item.dataset.path === state.focused) ?? items[0])?.focus();
    }, [state]);

    // Keep the center of the visible part in place
    useLayoutEffect(() => {
        const viewport = viewportRef.current!;
        const scale = zoom / centeredZoomRef.current;
        centeredZoomRef.current = zoom;
        if (scale !== 1) {
            const { clientWidth, clientHeight, scrollLeft, scrollTop } = viewport;
            viewport.scrollTo(
                (scrollLeft + clientWidth / 2) * scale - clientWidth / 2,
                (scrollTop + clientHeight / 2) * scale - clientHeight / 2
            );
        }
    }, [zoom]);

    const changeZoom = (newZoom: number) => {
        state.zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, newZoom));
        setZoom(state.zoom);
    };

    const handleFocus = (event: FocusEvent<HTMLElement>) => {
        state.focused = getItem(event.target)?.dataset.path;
    };

    const handlePointerDown = (event: PointerEvent<HTMLElement>) => {
        // Touch devices scroll natively
        if (event.pointerType === "mouse" && event.button === 0) {
            const { scrollLeft, scrollTop } = event.currentTarget;
            dragRef.current = { x: event.clientX, y: event.clientY, left: scrollLeft, top: scrollTop };
        }
    };

    const handlePointerMove = (event: PointerEvent<HTMLElement>) => {
        const viewport = event.currentTarget;
        // The button might have been released outside of the viewport
        if (!dragRef.current || !(event.buttons & 1)) {
            dragRef.current = null;
            return;
        }
        const x = event.clientX - dragRef.current.x;
        const y = event.clientY - dragRef.current.y;
        if (!viewport.hasPointerCapture(event.pointerId)) {
            if (Math.hypot(x, y) < DRAG_THRESHOLD) {
                return;
            }
            // The click after dragging goes to the viewport instead of the link or button below the mouse
            viewport.setPointerCapture(event.pointerId);
        }
        viewport.scrollTo(dragRef.current.left - x, dragRef.current.top - y);
    };

    return (
        <Box sx={{ position: "relative" }}>
            <Paper sx={{ position: "absolute", right: 24, top: 8, zIndex: 1 }}>
                <IconButton aria-label="Zoom in" disabled={zoom >= MAX_ZOOM} onClick={() => changeZoom(zoom * 1.1)}>
                    <AddIcon />
                </IconButton>
                <Divider />
                <IconButton aria-label="Reset zoom" disabled={zoom === 1} onClick={() => changeZoom(1)}>
                    <RestartAltIcon />
                </IconButton>
                <Divider />
                <IconButton aria-label="Zoom out" disabled={zoom <= MIN_ZOOM} onClick={() => changeZoom(zoom / 1.1)}>
                    <RemoveIcon />
                </IconButton>
            </Paper>
            <Box
                ref={viewportRef}
                onFocus={handleFocus}
                onKeyDown={handleKeyDown}
                onPointerDown={handlePointerDown}
                onPointerMove={handlePointerMove}
                sx={{
                    // The rest of the window below the header of the page
                    height: "calc(100vh - 200px)",
                    minHeight: 300,
                    // Scroll wide trees here, otherwise the layout gets as wide as the tree
                    contain: "inline-size",
                    overflow: "auto",
                    padding: 2,
                    cursor: "grab",
                    "&:active": { cursor: "grabbing" },
                    userSelect: "none",
                }}
            >
                <Box sx={{ width: "max-content" }} style={{ zoom }}>
                    {children}
                </Box>
            </Box>
        </Box>
    );
};

export default DependencyTreeViewport;
