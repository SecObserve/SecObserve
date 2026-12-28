import { RaRecord } from "react-admin";

export interface ProductAuditEvent extends RaRecord {
    id: number;
    product: number;
    product_name: string;
    is_product_group: boolean;
    created: string;
    user: number | null;
    user_full_name: string;
    object_type: string;
    object_id: number;
    object_name: string;
    action: string;
    changes: Record<string, { old: any; new: any }> | null;
}

// Mirrors backend/application/audit_trail/types.py
export const OBJECT_TYPE_CHOICES = [
    "Product",
    "Branch",
    "Service",
    "Product rule",
    "API configuration",
    "Product member",
    "Product authorization group member",
    "ScanCode.io project",
    "Webhook",
    "Assessment",
    "Uploaded file",
    "API token",
].map((object_type) => ({ id: object_type, name: object_type }));

// Mirrors backend/application/audit_trail/types.py
export const INSTANCE_OBJECT_TYPE_CHOICES = [
    "User",
    "Authorization group",
    "Authorization group member",
    "API token",
    "Instance permission",
    "JWT secret",
    "License group",
    "License group member",
    "License group authorization group member",
    "License policy",
    "License policy item",
    "License policy member",
    "License policy authorization group member",
    "General rule",
    "Global webhook",
    "Imported VEX document",
    "VEX counter",
    "Settings",
].map((object_type) => ({ id: object_type, name: object_type }));

export const ALL_OBJECT_TYPE_CHOICES = [
    ...OBJECT_TYPE_CHOICES,
    ...INSTANCE_OBJECT_TYPE_CHOICES.filter((choice) => !OBJECT_TYPE_CHOICES.some((other) => other.id === choice.id)),
];
