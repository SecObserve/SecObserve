import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import { Button } from "@mui/material";
import { MouseEvent, useState } from "react";
import { useNotify, useRecordContext } from "react-admin";

import { fetch_get } from "../access_control/auth_provider/fetch_instance";

const RunReportButton = () => {
    const report = useRecordContext();
    const notify = useNotify();
    const [running, setRunning] = useState(false);

    if (!report) {
        return null;
    }

    const runReport = (event: MouseEvent) => {
        // The button is in a clickable row of the list
        event.stopPropagation();
        setRunning(true);
        fetch_get("/reports/" + report.id + "/run/")
            .then(async (response) => {
                const url = window.URL.createObjectURL(await response.blob());
                const link = document.createElement("a");
                link.href = url;
                link.download =
                    report.name.replace(/[\\/:*?"<>|\s]+/g, "_") + (report.format === "CSV" ? ".csv" : ".xlsx");
                link.click();
                window.URL.revokeObjectURL(url);
                notify("Report downloaded", { type: "success" });
            })
            .catch((error) => notify(error.message, { type: "warning" }))
            .finally(() => setRunning(false));
    };

    return (
        <Button
            size="small"
            startIcon={<PlayArrowIcon />}
            onClick={runReport}
            loading={running}
            loadingPosition="start"
        >
            Run
        </Button>
    );
};

export default RunReportButton;
