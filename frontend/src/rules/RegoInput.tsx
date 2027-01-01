import { StreamLanguage } from "@codemirror/language";
import { Box, FormHelperText } from "@mui/material";
// @ts-expect-error Types are expected but none could be found
import { basicDark } from "cm6-theme-basic-dark";
// @ts-expect-error Types are expected but none could be found
import { basicLight } from "cm6-theme-basic-light";
import { EditorView, basicSetup } from "codemirror";
import { useEffect, useRef } from "react";
import { InputHelperText, ThemeType, Validator, useInput } from "react-admin";

import { getTheme } from "../access_control/users/functions";

// Only recognizes tokens, the syntax is not checked
const regoLanguage = StreamLanguage.define({
    name: "rego",
    startState: () => ({ inRawString: false }),
    token: (stream, state) => {
        // Raw strings are the only tokens that can span several lines
        if (state.inRawString || stream.eat("`")) {
            state.inRawString = !stream.skipTo("`");
            if (state.inRawString) {
                stream.skipToEnd();
            } else {
                stream.next();
            }
            return "string";
        }
        if (stream.eatSpace()) return null;
        if (stream.match(/^#.*/)) return "comment";
        if (stream.match(/^"(?:\\.|[^"\\])*"?/)) return "string";
        if (stream.match(/^\d[\w.]*/)) return "number";
        // "contains" is a keyword in rule heads and a built-in function when it is called
        if (stream.match(/^(?:as|default|else|every|if|import|in|not|package|some|with|contains(?!\())\b/)) {
            return "keyword";
        }
        if (stream.match(/^(?:true|false)\b/)) return "bool";
        if (stream.match(/^null\b/)) return "null";
        if (stream.match(/^[a-z_][\w.]*(?=\()/i)) return "variableName.function";
        if (stream.match(/^[a-z_]\w*/i)) return "variableName";
        // Consumed with the dot, so that fields like "input.some" are not taken for keywords
        if (stream.match(/^\.[a-z_]\w*/i)) return "propertyName";
        if (stream.match(/^(?:[:=!<>]=|[-+*/%|&=<>])/)) return "operator";
        stream.next();
        return null;
    },
    languageData: {
        closeBrackets: { brackets: ["(", "[", "{", '"', "`"] },
        commentTokens: { line: "#" },
    },
});

// Shared with RegoField, so that editing and viewing look the same
export const regoExtensions = (theme: ThemeType) => [
    theme === "dark" ? basicDark : basicLight,
    regoLanguage,
    EditorView.lineWrapping,
];

// 120 characters plus padding and border, less if the window is too narrow
export const regoWidth = {
    display: "grid",
    gridTemplateColumns: "minmax(0, calc(120ch + 10px))",
    fontFamily: "monospace",
    fontSize: "0.875rem",
    letterSpacing: "normal", // "ch" does not include the letter spacing of the theme
};

interface RegoInputProps {
    source: string;
    label: string;
    validate?: Validator | Validator[];
}

const RegoInput = ({ source, label, validate }: RegoInputProps) => {
    const { id, field, fieldState } = useInput({ source, validate });
    const parentRef = useRef<HTMLDivElement>(null);
    const viewRef = useRef<EditorView>(null);
    const helperTextId = `${id}-helper-text`;

    useEffect(() => {
        const view = new EditorView({
            parent: parentRef.current!,
            doc: field.value,
            extensions: [
                basicSetup,
                regoExtensions(getTheme()),
                EditorView.contentAttributes.of({ id, "aria-label": label, "aria-describedby": helperTextId }),
                EditorView.updateListener.of((update) => {
                    if (update.docChanged) field.onChange(update.state.doc.toString());
                }),
            ],
        });
        viewRef.current = view;
        field.ref(view.contentDOM); // lets the form focus the editor when the validation fails
        return () => view.destroy();
    }, []); // eslint-disable-line react-hooks/exhaustive-deps

    // Take over values that were not typed into the editor, e.g. when the form is reset
    useEffect(() => {
        const view = viewRef.current!;
        const doc = view.state.toText(field.value);
        if (!doc.eq(view.state.doc)) {
            view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: doc } });
        }
    }, [field.value]);

    return (
        // Wider than RegoField by the gutter with up to 3 digits, so that 120 characters still fit
        <Box sx={{ ...regoWidth, gridTemplateColumns: "minmax(0, calc(120ch + 55px))" }}>
            <Box
                ref={parentRef}
                onBlur={field.onBlur}
                sx={{
                    "& .cm-editor": {
                        border: 1,
                        borderColor: fieldState.invalid ? "error.main" : "divider",
                        borderRadius: 1,
                        overflow: "hidden",
                    },
                    "& .cm-editor.cm-focused": { outline: "none", borderColor: "primary.main" },
                    // The selection is drawn behind the lines, the background of the active line would hide it
                    "& .cm-editor .cm-activeLine": { backgroundColor: "transparent" },
                    "& .cm-content": { minHeight: "10em", fontSize: "0.875rem" },
                }}
            />
            <FormHelperText id={helperTextId} error={fieldState.invalid}>
                <InputHelperText error={fieldState.error?.message} />
            </FormHelperText>
        </Box>
    );
};

export default RegoInput;
