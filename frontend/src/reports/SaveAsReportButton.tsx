import { Button } from "@mui/material";
import { useNavigate } from "react-router-dom";

import reports from ".";
import { saveAsReport } from "./functions";

type SaveAsReportButtonProps = {
    entity: string;
    query: () => string;
};

const SaveAsReportButton = ({ entity, query }: SaveAsReportButtonProps) => {
    const navigate = useNavigate();

    return (
        <Button
            size="small"
            startIcon={<reports.icon />}
            onClick={() => saveAsReport(navigate, entity, query())}
            sx={{ whiteSpace: "nowrap", alignSelf: "center" }}
        >
            Save as report
        </Button>
    );
};

export default SaveAsReportButton;
