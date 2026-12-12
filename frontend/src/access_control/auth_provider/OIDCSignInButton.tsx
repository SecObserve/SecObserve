import LoginIcon from "@mui/icons-material/Login";
import { Button } from "@mui/material";
import { useAuth } from "react-oidc-context";

import { OIDC_LOGIN_REFUSED } from "./oidc";

export const OIDCSignInButton = () => {
    const auth = useAuth();

    const handleLogin = () => {
        // After a refusal, the provider has to ask for credentials, otherwise it sends the same user back
        auth.signinRedirect(sessionStorage.getItem(OIDC_LOGIN_REFUSED) ? { prompt: "login" } : undefined);
    };
    return (
        <Button variant="contained" onClick={() => handleLogin()} startIcon={<LoginIcon />}>
            Enterprise Sign in
        </Button>
    );
};
