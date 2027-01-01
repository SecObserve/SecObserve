import { EditorState } from "@codemirror/state";
import { Box } from "@mui/material";
import { EditorView } from "codemirror";
import { useEffect, useRef } from "react";

import { getTheme } from "../access_control/users/functions";
import { regoExtensions, regoWidth } from "./RegoInput";

interface RegoFieldProps {
    value: string;
}

// Read-only counterpart of RegoInput with the same syntax highlighting
const RegoField = ({ value }: RegoFieldProps) => {
    const parentRef = useRef<HTMLDivElement>(null);
    const theme = getTheme();

    useEffect(() => {
        const view = new EditorView({
            parent: parentRef.current!,
            doc: value,
            extensions: [
                regoExtensions(theme),
                EditorView.editable.of(false),
                EditorState.readOnly.of(true), // "editable" does not prevent cutting and dropping text
            ],
        });
        return () => view.destroy();
    }, [value, theme]);

    return (
        <Box
            ref={parentRef}
            sx={{
                ...regoWidth,
                "& .cm-editor": { borderRadius: 1, overflow: "hidden" },
                "& .cm-editor .cm-content": { fontSize: "0.875rem" },
                // The selection is hardly visible in CodeMirror's dark theme, see MarkdownEdit.css
                "& .cm-editor .cm-content ::selection": { backgroundColor: "rgba(51, 153, 255, 0.3)" },
            }}
        />
    );
};

export default RegoField;
