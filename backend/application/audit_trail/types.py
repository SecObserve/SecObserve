class Audit_Action:
    CREATED = "Created"
    CHANGED = "Changed"
    DELETED = "Deleted"
    DOWNLOADED = "Downloaded"
    # Approvals use the approval status as action, e.g. "Approved", "Approved with edits" or "Rejected"


class Audit_Object_Type:
    PRODUCT = "Product"
    BRANCH = "Branch"
    SERVICE = "Service"
    PRODUCT_RULE = "Product rule"
    API_CONFIGURATION = "API configuration"
    PRODUCT_MEMBER = "Product member"
    PRODUCT_AUTHORIZATION_GROUP_MEMBER = "Product authorization group member"
    SCANCODEIO_PROJECT = "ScanCode.io project"
    WEBHOOK = "Webhook"
    ASSESSMENT = "Assessment"
    UPLOADED_FILE = "Uploaded file"
    API_TOKEN = "API token"

    # Instance level
    USER = "User"
    AUTHORIZATION_GROUP = "Authorization group"
    AUTHORIZATION_GROUP_MEMBER = "Authorization group member"
    INSTANCE_PERMISSION = "Instance permission"
    JWT_SECRET = "JWT secret"
    LICENSE_GROUP = "License group"
    LICENSE_GROUP_MEMBER = "License group member"
    LICENSE_GROUP_AUTHORIZATION_GROUP_MEMBER = "License group authorization group member"
    LICENSE_POLICY = "License policy"
    LICENSE_POLICY_ITEM = "License policy item"
    LICENSE_POLICY_MEMBER = "License policy member"
    LICENSE_POLICY_AUTHORIZATION_GROUP_MEMBER = "License policy authorization group member"
    GENERAL_RULE = "General rule"
    GLOBAL_WEBHOOK = "Global webhook"
    VEX_DOCUMENT = "Imported VEX document"
    VEX_COUNTER = "VEX counter"
    SETTINGS = "Settings"

    OBJECT_TYPE_CHOICES = [
        (PRODUCT, PRODUCT),
        (BRANCH, BRANCH),
        (SERVICE, SERVICE),
        (PRODUCT_RULE, PRODUCT_RULE),
        (API_CONFIGURATION, API_CONFIGURATION),
        (PRODUCT_MEMBER, PRODUCT_MEMBER),
        (PRODUCT_AUTHORIZATION_GROUP_MEMBER, PRODUCT_AUTHORIZATION_GROUP_MEMBER),
        (SCANCODEIO_PROJECT, SCANCODEIO_PROJECT),
        (WEBHOOK, WEBHOOK),
        (ASSESSMENT, ASSESSMENT),
        (UPLOADED_FILE, UPLOADED_FILE),
        (API_TOKEN, API_TOKEN),
        (USER, USER),
        (AUTHORIZATION_GROUP, AUTHORIZATION_GROUP),
        (AUTHORIZATION_GROUP_MEMBER, AUTHORIZATION_GROUP_MEMBER),
        (INSTANCE_PERMISSION, INSTANCE_PERMISSION),
        (JWT_SECRET, JWT_SECRET),
        (LICENSE_GROUP, LICENSE_GROUP),
        (LICENSE_GROUP_MEMBER, LICENSE_GROUP_MEMBER),
        (LICENSE_GROUP_AUTHORIZATION_GROUP_MEMBER, LICENSE_GROUP_AUTHORIZATION_GROUP_MEMBER),
        (LICENSE_POLICY, LICENSE_POLICY),
        (LICENSE_POLICY_ITEM, LICENSE_POLICY_ITEM),
        (LICENSE_POLICY_MEMBER, LICENSE_POLICY_MEMBER),
        (LICENSE_POLICY_AUTHORIZATION_GROUP_MEMBER, LICENSE_POLICY_AUTHORIZATION_GROUP_MEMBER),
        (GENERAL_RULE, GENERAL_RULE),
        (GLOBAL_WEBHOOK, GLOBAL_WEBHOOK),
        (VEX_DOCUMENT, VEX_DOCUMENT),
        (VEX_COUNTER, VEX_COUNTER),
        (SETTINGS, SETTINGS),
    ]
