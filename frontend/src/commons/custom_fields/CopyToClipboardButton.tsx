import { Button, ButtonProps } from "@mui/material";
import { useNotify } from "react-admin";

type CopyToClipboardButtonProps = Pick<ButtonProps, "variant" | "size"> & {
    text: string;
    message?: string;
};

const CopyToClipboardButton = (props: CopyToClipboardButtonProps) => {
    const notify = useNotify();
    const handleClick = () => {
        navigator.clipboard.writeText(props.text);
        notify(props.message ?? "Product API token copied to clipboard");
    };

    return (
        <Button onClick={handleClick} variant={props.variant ?? "contained"} size={props.size}>
            Copy
        </Button>
    );
};

export default CopyToClipboardButton;
