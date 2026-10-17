/**
 * Admin Dashboard Module Configuration
 * Single source of truth for the frontend navigation, tables, filters, and edit schemas.
 */
const ADMIN_CONFIG = {
  title: "Payments Engine",
  subtitle: "Multi-Tenant Payment Orchestration",
  defaultPageSize: 10,
  modules: [
    {
      id: "apps",
      name: "Tenant Apps",
      icon: "app-window",
      endpoint: "/api/v1/admin/apps",
      primaryKey: "id",
      description: "Registered client applications and API key identities",
      columns: [
        { field: "id", label: "App ID", isKey: true },
        { field: "name", label: "Name" },
        { field: "api_key_prefix", label: "API Key Prefix", type: "badge" },
        { field: "created_at", label: "Created At", type: "datetime" }
      ],
      filters: [
        { field: "search", label: "Search", type: "text", placeholder: "Search app name or ID..." }
      ],
      editableFields: [
        { field: "name", label: "App Name", type: "text", required: true }
      ],
      allowCreate: true,
      createFields: [
        { field: "id", label: "App ID (slug)", type: "text", required: true, placeholder: "e.g. project_gamma" },
        { field: "name", label: "App Name", type: "text", required: true, placeholder: "e.g. Project Gamma Tools" }
      ],
      hasKeyRotation: true
    },
    {
      id: "plans",
      name: "Dynamic Plans",
      icon: "tags",
      endpoint: "/api/v1/admin/plans",
      primaryKey: "id",
      description: "Subscription & prepaid validity pricing catalog",
      columns: [
        { field: "id", label: "Plan ID", isKey: true },
        { field: "app_id", label: "App ID", type: "badge" },
        { field: "name", label: "Plan Name" },
        { field: "amount", label: "Amount", type: "currency" },
        { field: "duration_days", label: "Duration (Days)" },
        { field: "is_active", label: "Status", type: "boolean_status" },
        { field: "metadata", label: "Metadata", type: "json" }
      ],
      filters: [
        { field: "app_id", label: "App ID", type: "text", placeholder: "Filter by App ID..." },
        { field: "active_only", label: "Status", type: "select", options: [
            { label: "All Plans", value: "" },
            { label: "Active Only", value: "true" },
            { label: "Inactive Only", value: "false" }
          ] 
        },
        { field: "search", label: "Search", type: "text", placeholder: "Search plan name..." }
      ],
      editableFields: [
        { field: "name", label: "Plan Name", type: "text", required: true },
        { field: "amount", label: "Amount", type: "number", required: true },
        { field: "currency", label: "Currency (e.g. INR, USD)", type: "text", required: true },
        { field: "duration_days", label: "Duration (Days)", type: "number", required: true },
        { field: "is_active", label: "Active Plan", type: "checkbox" },
        { field: "metadata", label: "Metadata (JSON)", type: "textarea", placeholder: '{\n  "tier": "gold"\n}' }
      ],
      allowCreate: true,
      createFields: [
        { field: "id", label: "Plan ID", type: "text", required: true, placeholder: "e.g. pro_annual" },
        { field: "app_id", label: "App ID", type: "text", required: true, placeholder: "e.g. project_alpha" },
        { field: "name", label: "Plan Name", type: "text", required: true, placeholder: "e.g. Pro Annual Pass" },
        { field: "amount", label: "Amount", type: "number", required: true, placeholder: "999.00" },
        { field: "currency", label: "Currency", type: "text", required: true, placeholder: "INR" },
        { field: "duration_days", label: "Duration (Days)", type: "number", required: true, placeholder: "365" },
        { field: "metadata", label: "Metadata (JSON)", type: "textarea", placeholder: '{\n  "tier": "pro",\n  "quota": 1000\n}' }
      ]
    },
    {
      id: "payments",
      name: "Payments & Orders",
      icon: "credit-card",
      endpoint: "/api/v1/admin/payments",
      primaryKey: "id",
      description: "Financial order lifecycles and transactions",
      columns: [
        { field: "id", label: "Payment ID", isKey: true },
        { field: "app_id", label: "App ID", type: "badge" },
        { field: "user_id", label: "User ID" },
        { field: "amount", label: "Amount", type: "currency" },
        { field: "gateway", label: "Gateway", type: "badge" },
        { field: "status", label: "Status", type: "status_pill" },
        { field: "metadata", label: "Metadata", type: "json" },
        { field: "created_at", label: "Created At", type: "datetime" }
      ],
      filters: [
        { field: "app_id", label: "App ID", type: "text", placeholder: "Filter by App ID..." },
        { field: "user_id", label: "User ID", type: "text", placeholder: "Filter by User ID..." },
        { field: "gateway", label: "Gateway", type: "select", options: [
            { label: "All Gateways", value: "" },
            { label: "Razorpay", value: "RAZORPAY" },
            { label: "Stripe", value: "STRIPE" },
            { label: "PayPal", value: "PAYPAL" }
          ] 
        },
        { field: "status", label: "Status", type: "select", options: [
            { label: "All Statuses", value: "" },
            { label: "Pending", value: "PENDING" },
            { label: "Success", value: "SUCCESS" },
            { label: "Failed", value: "FAILED" }
          ]
        },
        { field: "search", label: "Search", type: "text", placeholder: "Search payment or user ID..." }
      ],
      editableFields: [
        { field: "status", label: "Payment Status", type: "select", required: true, options: [
            { label: "PENDING", value: "PENDING" },
            { label: "SUCCESS", value: "SUCCESS" },
            { label: "FAILED", value: "FAILED" }
          ]
        },
        { field: "metadata", label: "Metadata (JSON)", type: "textarea", placeholder: '{\n  "note": "Reconciled"\n}' }
      ]
    },
    {
      id: "user_entitlements",
      name: "User Entitlements",
      icon: "shield-check",
      endpoint: "/api/v1/admin/entitlements",
      primaryKey: "id",
      description: "Active access windows and prepaid validity",
      columns: [
        { field: "id", label: "ID", isKey: true },
        { field: "app_id", label: "App ID", type: "badge" },
        { field: "user_id", label: "User ID" },
        { field: "plan_id", label: "Plan ID" },
        { field: "starts_at", label: "Starts At", type: "datetime" },
        { field: "expires_at", label: "Expires At", type: "datetime" },
        { field: "status", label: "Status", type: "status_pill" }
      ],
      filters: [
        { field: "app_id", label: "App ID", type: "text", placeholder: "Filter by App ID..." },
        { field: "user_id", label: "User ID", type: "text", placeholder: "Filter by User ID..." },
        { field: "status", label: "Status", type: "select", options: [
            { label: "All Statuses", value: "" },
            { label: "Active", value: "ACTIVE" },
            { label: "Expired", value: "EXPIRED" },
            { label: "Revoked", value: "REVOKED" }
          ]
        },
        { field: "search", label: "Search", type: "text", placeholder: "Search user or plan ID..." }
      ],
      editableFields: [
        { field: "status", label: "Status", type: "select", required: true, options: [
            { label: "ACTIVE", value: "ACTIVE" },
            { label: "EXPIRED", value: "EXPIRED" },
            { label: "REVOKED", value: "REVOKED" }
          ]
        },
        { field: "expires_at", label: "Expires At", type: "datetime", required: true }
      ]
    },
    {
      id: "app_gateway_configs",
      name: "Gateway Configs",
      icon: "key",
      endpoint: "/api/v1/admin/gateway-configs",
      createEndpoint: "/api/v1/admin/gateway-configs",
      updateEndpointPrefix: "/api/v1/admin/gateway-configs",
      primaryKey: "id",
      description: "Per-tenant gateway credentials and active statuses",
      allowCreate: true,
      isBatchGatewayCreate: true,
      createFields: [
        { field: "app_id", label: "App ID", type: "text", required: true, placeholder: "e.g. project_alpha" },
        { field: "gateway", label: "Gateway Type", type: "select", required: true, options: [
            { label: "Razorpay", value: "RAZORPAY" },
            { label: "Stripe", value: "STRIPE" },
            { label: "PayPal", value: "PAYPAL" }
          ]
        },
        { 
          field: "credentials", 
          label: "Credentials (JSON)", 
          type: "textarea", 
          required: true, 
          placeholder: '{\n  "key_id": "rzp_test_SampleKey123",\n  "key_secret": "SampleSecret456",\n  "webhook_secret": "whsec_Sample789"\n}' 
        },
        { field: "is_active", label: "Active", type: "checkbox", defaultValue: true }
      ],
      columns: [
        { field: "id", label: "Config ID", isKey: true },
        { field: "app_id", label: "App ID", type: "badge" },
        { field: "gateway", label: "Gateway", type: "badge" },
        { field: "is_active", label: "Active", type: "boolean_status" }
      ],
      filters: [
        { field: "app_id", label: "App ID", type: "text", placeholder: "Filter by App ID..." },
        { field: "gateway", label: "Gateway", type: "select", options: [
            { label: "All Gateways", value: "" },
            { label: "Razorpay", value: "RAZORPAY" },
            { label: "Stripe", value: "STRIPE" },
            { label: "PayPal", value: "PAYPAL" }
          ]
        }
      ],
      editableFields: [
        { field: "is_active", label: "Is Active", type: "checkbox" }
      ]
    }
  ]
};
