import { Tooltip, Typography } from "@mui/material";
import { useFieldValue } from "react-admin";

import { format_date, format_time, humanReadableDate } from "../functions";

interface TimestampFieldProps {
    source: string;
    label?: string;
    sortBy?: string;
}

// Datagrid reads label and sortBy from this element's props.
export const TimestampField = ({ source }: TimestampFieldProps) => {
    const value = useFieldValue({ source });

    if (!value) {
        return null;
    }

    return (
        <Tooltip describeChild title={`${format_date(value)}, ${format_time(value)}`}>
            <Typography component="time" dateTime={value} sx={{ whiteSpace: "nowrap" }} variant="body2">
                {humanReadableDate(value)}
            </Typography>
        </Tooltip>
    );
};
