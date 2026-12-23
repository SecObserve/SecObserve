import AccountTreeIcon from "@mui/icons-material/AccountTree";
import { useGetList } from "react-admin";
import { useNavigate } from "react-router";

import SmallButton from "../../commons/custom_fields/SmallButton";
import { useBranchFilter } from "../../core/products/BranchFilterContext";

type DependencyTreeButtonProps = {
    product: any;
};

const DependencyTreeButton = ({ product }: DependencyTreeButtonProps) => {
    const navigate = useNavigate();
    const { licensesBranch } = useBranchFilter();

    // Every vulnerability check with license components is an uploaded SBOM, the tree starts with the latest one
    const { data } = useGetList("vulnerability_checks", {
        pagination: { page: 1, perPage: 1 },
        filter: { product: product.id, branch: licensesBranch, for_license_components: true },
        sort: { field: "last_import", order: "DESC" },
    });

    return (
        <SmallButton
            title="Dependency tree"
            icon={<AccountTreeIcon />}
            onClick={() => navigate(`/products/${product.id}/dependency_tree/${data?.[0].id}`)}
            disabled={!data?.length}
        />
    );
};

export default DependencyTreeButton;
