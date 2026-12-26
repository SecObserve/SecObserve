class Severity:
    SEVERITY_UNKNOWN = "Unknown"
    SEVERITY_NONE = "None"
    SEVERITY_LOW = "Low"
    SEVERITY_HIGH = "High"
    SEVERITY_MEDIUM = "Medium"
    SEVERITY_CRITICAL = "Critical"

    SEVERITY_CHOICES = [
        (SEVERITY_UNKNOWN, SEVERITY_UNKNOWN),
        (SEVERITY_NONE, SEVERITY_NONE),
        (SEVERITY_LOW, SEVERITY_LOW),
        (SEVERITY_MEDIUM, SEVERITY_MEDIUM),
        (SEVERITY_HIGH, SEVERITY_HIGH),
        (SEVERITY_CRITICAL, SEVERITY_CRITICAL),
    ]

    NUMERICAL_SEVERITIES = {
        SEVERITY_UNKNOWN: 6,
        SEVERITY_NONE: 5,
        SEVERITY_LOW: 4,
        SEVERITY_MEDIUM: 3,
        SEVERITY_HIGH: 2,
        SEVERITY_CRITICAL: 1,
    }


class Status:
    STATUS_OPEN = "Open"
    STATUS_AFFECTED = "Affected"
    STATUS_RESOLVED = "Resolved"
    STATUS_DUPLICATE = "Duplicate"
    STATUS_FALSE_POSITIVE = "False positive"
    STATUS_IN_REVIEW = "In review"
    STATUS_NOT_AFFECTED = "Not affected"
    STATUS_NOT_SECURITY = "Not security"
    STATUS_RISK_ACCEPTED = "Risk accepted"

    STATUS_CHOICES = [
        (STATUS_OPEN, STATUS_OPEN),
        (STATUS_AFFECTED, STATUS_AFFECTED),
        (STATUS_RESOLVED, STATUS_RESOLVED),
        (STATUS_DUPLICATE, STATUS_DUPLICATE),
        (STATUS_FALSE_POSITIVE, STATUS_FALSE_POSITIVE),
        (STATUS_IN_REVIEW, STATUS_IN_REVIEW),
        (STATUS_NOT_AFFECTED, STATUS_NOT_AFFECTED),
        (STATUS_NOT_SECURITY, STATUS_NOT_SECURITY),
        (STATUS_RISK_ACCEPTED, STATUS_RISK_ACCEPTED),
    ]

    STATUS_LIST = [
        STATUS_OPEN,
        STATUS_AFFECTED,
        STATUS_RESOLVED,
        STATUS_DUPLICATE,
        STATUS_FALSE_POSITIVE,
        STATUS_IN_REVIEW,
        STATUS_NOT_AFFECTED,
        STATUS_NOT_SECURITY,
        STATUS_RISK_ACCEPTED,
    ]

    STATUS_ACTIVE = [STATUS_OPEN, STATUS_AFFECTED, STATUS_IN_REVIEW]

    STATUS_INACTIVE = [
        STATUS_RESOLVED,
        STATUS_DUPLICATE,
        STATUS_FALSE_POSITIVE,
        STATUS_NOT_AFFECTED,
        STATUS_NOT_SECURITY,
        STATUS_RISK_ACCEPTED,
    ]


class Assessment_Status:
    ASSESSMENT_STATUS_APPROVED = "Approved"
    ASSESSMENT_STATUS_APPROVED_WITH_EDITS = "Approved with edits"
    ASSESSMENT_STATUS_NEEDS_APPROVAL = "Needs approval"
    ASSESSMENT_STATUS_REJECTED = "Rejected"
    ASSESSMENT_STATUS_AUTO_APPROVED = "Auto approved"
    ASSESSMENT_STATUS_REMOVED = "Removed"

    ASSESSMENT_STATUS_CHOICES = [
        (ASSESSMENT_STATUS_APPROVED, ASSESSMENT_STATUS_APPROVED),
        (ASSESSMENT_STATUS_APPROVED_WITH_EDITS, ASSESSMENT_STATUS_APPROVED_WITH_EDITS),
        (ASSESSMENT_STATUS_NEEDS_APPROVAL, ASSESSMENT_STATUS_NEEDS_APPROVAL),
        (ASSESSMENT_STATUS_REJECTED, ASSESSMENT_STATUS_REJECTED),
        (ASSESSMENT_STATUS_AUTO_APPROVED, ASSESSMENT_STATUS_AUTO_APPROVED),
        (ASSESSMENT_STATUS_REMOVED, ASSESSMENT_STATUS_REMOVED),
    ]

    ASSESSMENT_STATUS_CHOICES_APPROVAL = [
        (ASSESSMENT_STATUS_APPROVED, ASSESSMENT_STATUS_APPROVED),
        (ASSESSMENT_STATUS_APPROVED_WITH_EDITS, ASSESSMENT_STATUS_APPROVED_WITH_EDITS),
        (ASSESSMENT_STATUS_REJECTED, ASSESSMENT_STATUS_REJECTED),
    ]


class Product_Invitation_Status:
    INVITATION_STATUS_PENDING = "Pending"
    INVITATION_STATUS_ACCEPTED = "Accepted"
    INVITATION_STATUS_EXPIRED = "Expired"
    INVITATION_STATUS_REVOKED = "Revoked"

    INVITATION_STATUS_CHOICES = [
        (INVITATION_STATUS_PENDING, INVITATION_STATUS_PENDING),
        (INVITATION_STATUS_ACCEPTED, INVITATION_STATUS_ACCEPTED),
        (INVITATION_STATUS_EXPIRED, INVITATION_STATUS_EXPIRED),
        (INVITATION_STATUS_REVOKED, INVITATION_STATUS_REVOKED),
    ]


class Observation_Log_Comment:
    COMMENT_SET_BY_PARSER = "Set by parser"
    COMMENT_UPDATED_BY_PARSER = "Updated by parser"
    COMMENT_NOT_FOUND_IN_LATEST_SCAN = "Observation not found in latest scan"
    COMMENT_FOUND_FOR_DOCKER_IMAGE = "Same observation found for a docker image"
    COMMENT_CVSS_UPDATED_BY_CVSS_BT = "CVSS vector updated by cvss-bt"

    # Comments written automatically during import. They carry no human assessment and must not be
    # used as a VEX justification or impact statement.
    AUTOMATED_COMMENTS = [
        COMMENT_SET_BY_PARSER,
        COMMENT_UPDATED_BY_PARSER,
        COMMENT_NOT_FOUND_IN_LATEST_SCAN,
        COMMENT_FOUND_FOR_DOCKER_IMAGE,
        COMMENT_CVSS_UPDATED_BY_CVSS_BT,
    ]

    COMMENT_CREATED_MANUALLY = "Observation created manually"
    COMMENT_CHANGED_MANUALLY = "Observation changed manually"
    COMMENT_RISK_ACCEPTANCE_EXPIRED = "Risk acceptance has expired."

    COMMENT_PREFIX_UPDATED_BY_PRODUCT_RULE = "Updated by product rule "
    COMMENT_PREFIX_UPDATED_BY_GENERAL_RULE = "Updated by general rule "
    COMMENT_PREFIX_UPDATED_BY_VEX_STATEMENT = "Updated by VEX statement from "

    COMMENT_PREFIX_REMOVED_PRODUCT_RULE = "Removed product "
    COMMENT_PREFIX_REMOVED_GENERAL_RULE = "Removed general "
    COMMENT_REMOVED_UNKNOWN_RULE = "Removed unknown rule"
    COMMENT_PREFIX_REMOVED_VEX_STATEMENT = "Removed VEX statement from "
    COMMENT_REMOVED_UNKNOWN_VEX_STATEMENT = "Removed unknown VEX statement"

    # Comments written by the system, which are not searched by the full text search.
    # Logs written by rules and VEX statements are excluded via their foreign keys as well, but these are
    # set to NULL when the rule or VEX statement is deleted. The logs of their removal never have a foreign key.
    FULL_TEXT_SEARCH_EXCLUDED_COMMENTS = AUTOMATED_COMMENTS + [
        COMMENT_CREATED_MANUALLY,
        COMMENT_CHANGED_MANUALLY,
        COMMENT_RISK_ACCEPTANCE_EXPIRED,
        COMMENT_REMOVED_UNKNOWN_RULE,
        COMMENT_REMOVED_UNKNOWN_VEX_STATEMENT,
    ]
    # The prefixes are as long as possible, to not exclude comments written by users, e.g. "Removed product from scope"
    FULL_TEXT_SEARCH_EXCLUDED_COMMENT_PREFIXES = [
        COMMENT_PREFIX_UPDATED_BY_PRODUCT_RULE,
        COMMENT_PREFIX_UPDATED_BY_GENERAL_RULE,
        COMMENT_PREFIX_UPDATED_BY_VEX_STATEMENT,
        # "<prefix>rule " has been written before rules got a type
        COMMENT_PREFIX_REMOVED_PRODUCT_RULE + "rule ",
        COMMENT_PREFIX_REMOVED_PRODUCT_RULE + "fields rule ",
        COMMENT_PREFIX_REMOVED_PRODUCT_RULE + "rego rule ",
        COMMENT_PREFIX_REMOVED_GENERAL_RULE + "rule ",
        COMMENT_PREFIX_REMOVED_GENERAL_RULE + "fields rule ",
        COMMENT_PREFIX_REMOVED_GENERAL_RULE + "rego rule ",
        COMMENT_PREFIX_REMOVED_VEX_STATEMENT,
    ]


class VEX_Justification:
    JUSTIFICATION_COMPONENT_NOT_PRESENT = "component_not_present"
    JUSTIFICATION_VULNERABLE_CODE_NOT_PRESENT = "vulnerable_code_not_present"
    JUSTIFICATION_VULNERABLE_CODE_CANNOT_BE_CONTROLLED_BY_ADVERSARY = (
        "vulnerable_code_cannot_be_controlled_by_adversary"
    )
    JUSTIFICATION_VULNERABLE_CODE_NOT_IN_EXECUTE_PATH = "vulnerable_code_not_in_execute_path"
    JUSTIFICATION_INLINE_MITIGATIONS_ALREADY_EXIST = "inline_mitigations_already_exist"
    JUSTIFICATION_CYCLONEDX_CODE_NOT_PRESENT = "code_not_present"
    JUSTIFICATION_CYCLONEDX_CODE_NOT_REACHABLE = "code_not_reachable"
    JUSTIFICATION_CYCLONEDX_REQUIRES_CONFIGURATION = "requires_configuration"
    JUSTIFICATION_CYCLONEDX_REQUIRES_DEPENDENCY = "requires_dependency"
    JUSTIFICATION_CYCLONEDX_REQUIRES_ENVIRONMENT = "requires_environment"
    JUSTIFICATION_CYCLONEDX_PROTECTED_BY_COMPILER = "protected_by_compiler"
    JUSTIFICATION_CYCLONEDX_PROTECTED_AT_RUNTIME = "protected_at_runtime"
    JUSTIFICATION_CYCLONEDX_PROTECTED_AT_PERIMETER = "protected_at_perimeter"
    JUSTIFICATION_CYCLONEDX_PROTECTED_BY_MITIGATING_CONTROL = "protected_by_mitigating_control"

    VEX_JUSTIFICATION_CHOICES = [
        (JUSTIFICATION_COMPONENT_NOT_PRESENT, JUSTIFICATION_COMPONENT_NOT_PRESENT),
        (JUSTIFICATION_VULNERABLE_CODE_NOT_PRESENT, JUSTIFICATION_VULNERABLE_CODE_NOT_PRESENT),
        (
            JUSTIFICATION_VULNERABLE_CODE_CANNOT_BE_CONTROLLED_BY_ADVERSARY,
            JUSTIFICATION_VULNERABLE_CODE_CANNOT_BE_CONTROLLED_BY_ADVERSARY,
        ),
        (
            JUSTIFICATION_VULNERABLE_CODE_NOT_IN_EXECUTE_PATH,
            JUSTIFICATION_VULNERABLE_CODE_NOT_IN_EXECUTE_PATH,
        ),
        (
            JUSTIFICATION_INLINE_MITIGATIONS_ALREADY_EXIST,
            JUSTIFICATION_INLINE_MITIGATIONS_ALREADY_EXIST,
        ),
        (
            JUSTIFICATION_CYCLONEDX_CODE_NOT_PRESENT,
            JUSTIFICATION_CYCLONEDX_CODE_NOT_PRESENT,
        ),
        (
            JUSTIFICATION_CYCLONEDX_CODE_NOT_REACHABLE,
            JUSTIFICATION_CYCLONEDX_CODE_NOT_REACHABLE,
        ),
        (
            JUSTIFICATION_CYCLONEDX_REQUIRES_CONFIGURATION,
            JUSTIFICATION_CYCLONEDX_REQUIRES_CONFIGURATION,
        ),
        (
            JUSTIFICATION_CYCLONEDX_REQUIRES_DEPENDENCY,
            JUSTIFICATION_CYCLONEDX_REQUIRES_DEPENDENCY,
        ),
        (
            JUSTIFICATION_CYCLONEDX_REQUIRES_ENVIRONMENT,
            JUSTIFICATION_CYCLONEDX_REQUIRES_ENVIRONMENT,
        ),
        (
            JUSTIFICATION_CYCLONEDX_PROTECTED_BY_COMPILER,
            JUSTIFICATION_CYCLONEDX_PROTECTED_BY_COMPILER,
        ),
        (
            JUSTIFICATION_CYCLONEDX_PROTECTED_AT_RUNTIME,
            JUSTIFICATION_CYCLONEDX_PROTECTED_AT_RUNTIME,
        ),
        (
            JUSTIFICATION_CYCLONEDX_PROTECTED_AT_PERIMETER,
            JUSTIFICATION_CYCLONEDX_PROTECTED_AT_PERIMETER,
        ),
        (
            JUSTIFICATION_CYCLONEDX_PROTECTED_BY_MITIGATING_CONTROL,
            JUSTIFICATION_CYCLONEDX_PROTECTED_BY_MITIGATING_CONTROL,
        ),
    ]


class VexRemediationCategory:
    VEX_REMEDIATION_CATEGORY_MITIGATION = "mitigation"
    VEX_REMEDIATION_CATEGORY_NO_FIX_PLANNED = "no_fix_planned"
    VEX_REMEDIATION_CATEGORY_NONE_AVAILABLE = "none_available"
    VEX_REMEDIATION_CATEGORY_VENDOR_FIX = "vendor_fix"
    VEX_REMEDIATION_CATEGORY_WORKAROUND = "workaround"

    VEX_REMEDIATION_CATEGORY_CHOICES = [
        (VEX_REMEDIATION_CATEGORY_MITIGATION, "Mitigation"),
        (VEX_REMEDIATION_CATEGORY_NO_FIX_PLANNED, "No fix planned"),
        (VEX_REMEDIATION_CATEGORY_NONE_AVAILABLE, "None available"),
        (VEX_REMEDIATION_CATEGORY_VENDOR_FIX, "Vendor fix"),
        (VEX_REMEDIATION_CATEGORY_WORKAROUND, "Workaround"),
    ]


class PURL_Type:
    PURL_TYPE_CHOICES = {
        "nuget": ".NET (nuget)",
        "apk": "Alpine Linux (apk)",
        "alpm": "Arch Linux (alpm)",
        "bazel": "Bazel",
        "otp": "BEAM/OTP (otp)",
        "bitbucket": "Bitbucket",
        "bitnami": "Bitnami",
        "conan": "C/C++ (conan)",
        "vcpkg": "C/C++ (vcpkg)",
        "chrome-extension": "Chrome (chrome-extension)",
        "conda": "Conda",
        "cpan": "CPAN Perl (cpan)",
        "cran": "CRAN R (cran)",
        "pub": "Dart (pub)",
        "deb": "Debian/Ubuntu (deb)",
        "docker": "Docker",
        "hex": "Elixir/Erlang (hex)",
        "generic": "Generic",
        "git": "Git",
        "github": "GitHub",
        "golang": "Go (golang)",
        "hackage": "Haskell (hackage)",
        "huggingface": "Hugging Face (huggingface)",
        "maven": "Java (maven)",
        "npm": "JavaScript/TypeScript (npm)",
        "julia": "Julia",
        "luarocks": "Lua (luarocks)",
        "brew": "macOS Homebrew (brew)",
        "mlflow": "MLflow",
        "opam": "OCaml (opam)",
        "oci": "OCI container (oci)",
        "composer": "PHP (composer)",
        "pypi": "Python (pypi)",
        "qpkg": "QNX (qpkg)",
        "rpm": "Red Hat/SUSE (rpm)",
        "gem": "Ruby (gem)",
        "cargo": "Rust (cargo)",
        "swid": "Software ID tag (swid)",
        "swift": "Swift",
        "cocoapods": "Swift/Objective-C (cocoapods)",
        "vscode-extension": "Visual Studio Code (vscode-extension)",
        "yocto": "Yocto",
    }


class OSVLinuxDistribution:
    DISTRIBUTION_ALMALINUX = "AlmaLinux"
    DISTRIBUTION_ALPINE = "Alpine"
    DISTRIBUTION_AZURE_LINUX = "Azure Linux"
    DISTRIBUTION_CHAINGUARD = "Chainguard"
    DISTRIBUTION_DEBIAN = "Debian"
    DISTRIBUTION_MAGEIA = "Mageia"
    DISTRIBUTION_OPENSUSE = "openSUSE"
    DISTRIBUTION_PHOTON_OS = "Photon OS"
    DISTRIBUTION_REDHAT = "Red Hat"
    DISTRIBUTION_ROCKY_LINUX = "Rocky Linux"
    DISTRIBUTION_SUSE = "SUSE"
    DISTRIBUTION_TUXCARE = "TuxCare"
    DISTRIBUTION_UBUNTU = "Ubuntu"
    DISTRIBUTION_WOLFI = "Wolfi"

    OSV_LINUX_DISTRIBUTION_CHOICES = [
        (DISTRIBUTION_ALMALINUX, DISTRIBUTION_ALMALINUX),
        (DISTRIBUTION_ALPINE, DISTRIBUTION_ALPINE),
        (DISTRIBUTION_AZURE_LINUX, DISTRIBUTION_AZURE_LINUX),
        (DISTRIBUTION_CHAINGUARD, DISTRIBUTION_CHAINGUARD),
        (DISTRIBUTION_DEBIAN, DISTRIBUTION_DEBIAN),
        (DISTRIBUTION_MAGEIA, DISTRIBUTION_MAGEIA),
        (DISTRIBUTION_OPENSUSE, DISTRIBUTION_OPENSUSE),
        (DISTRIBUTION_PHOTON_OS, DISTRIBUTION_PHOTON_OS),
        (DISTRIBUTION_REDHAT, DISTRIBUTION_REDHAT),
        (DISTRIBUTION_ROCKY_LINUX, DISTRIBUTION_ROCKY_LINUX),
        (DISTRIBUTION_SUSE, DISTRIBUTION_SUSE),
        (DISTRIBUTION_TUXCARE, DISTRIBUTION_TUXCARE),
        (DISTRIBUTION_UBUNTU, DISTRIBUTION_UBUNTU),
        (DISTRIBUTION_WOLFI, DISTRIBUTION_WOLFI),
    ]
