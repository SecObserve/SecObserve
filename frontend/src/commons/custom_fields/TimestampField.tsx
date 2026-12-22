import { Box, Typography } from "@mui/material";
import { useFieldValue } from "react-admin";

import { format_date, format_time, relativeDays } from "../functions";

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
        <Box component="time" dateTime={value}>
            <Typography component="div" variant="body2">
                <Box component="span" sx={{ whiteSpace: "nowrap" }}>
                    {format_date(value)},
                </Box>{" "}
                <Box component="span" sx={{ whiteSpace: "nowrap" }}>
                    {format_time(value)}
                </Box>
            </Typography>
            <Typography color="text.secondary" component="div" sx={{ whiteSpace: "nowrap" }} variant="caption">
                {relativeDays(value)}
            </Typography>
        </Box>
    );
};
