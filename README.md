# Payments Engine

A multi-tenant, multi-gateway Payment Orchestration Engine built with **Python & FastAPI**. Supports **Razorpay**, **Stripe**, and **PayPal** without recurring auto-pay complexity (fixed-period prepaid access model), complete with a dynamic plan catalog and per-app credential isolation.

---

## 🏛️ Architecture & Clean Layering

The project follows a strict **Controller $\rightarrow$ Service $\rightarrow$ Repository $\rightarrow$ DTO / Domain** architecture:

```
app/
├── core/
│   ├── config.py             # Environment settings (Pydantic BaseSettings)
│   ├── database.py           # Async SQLAlchemy engine & session factory
│   ├── security.py           # AES-256 (Fernet) credential encryption
│   └── dependencies.py       # FastAPI dependency injection for services
├── domain/                   # Database Entities / Tables (SQLAlchemy 2.0)
│   ├── base.py               # DeclarativeBase
│   ├── enums.py              # GatewayType, PaymentStatus, EntitlementStatus
│   ├── app.py                # Tenant apps (e.g. project_alpha)
│   ├── app_gateway_config.py # Encrypted per-tenant credentials
│   ├── plan.py               # Dynamic plan catalog (amount, duration_days)
│   ├── payment.py            # Financial transaction state (PENDING, SUCCESS)
│   └── user_entitlement.py   # Access validity window (starts_at, expires_at)
├── dto/                      # Data Transfer Objects (Pydantic v2)
│   ├── app_dto.py
│   ├── plan_dto.py
│   ├── payment_dto.py        # Normalized request & response models
│   ├── gateway_dto.py        # CheckoutType (MODAL vs REDIRECT)
│   └── entitlement_dto.py    # AccessCheckResponse
├── repositories/             # Data Access Layer
│   ├── base_repo.py          # Generic BaseRepository[T] with CRUD
│   ├── app_repo.py
│   ├── app_config_repo.py
│   ├── plan_repo.py
│   ├── payment_repo.py
│   └── entitlement_repo.py
├── gateways/                 # Gateway Abstraction Layer (Adapter + Factory)
│   ├── interface.py          # Abstract PaymentGatewayInterface
│   ├── factory.py            # PaymentGatewayFactory
│   ├── razorpay_gateway.py   # Razorpay Adapter (MODAL checkout)
│   ├── stripe_gateway.py     # Stripe Adapter (REDIRECT checkout)
│   └── paypal_gateway.py     # PayPal Adapter (Orders v2 API)
├── services/                 # Business Logic & Orchestration
│   ├── app_service.py
│   ├── plan_service.py
│   ├── payment_service.py
│   └── entitlement_service.py
├── controllers/              # FastAPI Routers (Thin HTTP entrypoints)
│   ├── app_controller.py
│   ├── plan_controller.py
│   ├── payment_controller.py
│   ├── webhook_controller.py
│   └── entitlement_controller.py
└── main.py                   # FastAPI Application Entrypoint
```

---

## 🚀 Getting Started

### 1. Activate the Virtual Environment
```powershell
.\venv\Scripts\Activate.ps1
```

### 2. Run the Development Server
```powershell
uvicorn app.main:app --reload --port 8000
```
- Interactive Swagger API Docs: `http://localhost:8000/docs`
- Redoc API Docs: `http://localhost:8000/redoc`

---

## 🔄 End-to-End Workflow & REST API Endpoints

### 1. Onboard a New App / Tenant & Receive Secret API Key
When a client application registers with the engine, it receives a secure, secret API key (e.g. `pe_project__37bc3b91...`). The key is hashed with SHA-256 and only the hash and prefix are stored in the database. The raw API key is returned **ONLY ONCE** upon creation:

```http
POST /api/v1/apps
Content-Type: application/json

{
  "id": "project_alpha",
  "name": "Project Alpha DevTool"
}
```

**Response (HTTP 201 Created):**
```json
{
  "id": "project_alpha",
  "name": "Project Alpha DevTool",
  "api_key": "pe_project__37bc3b910c49b0a955a9a3431b7e5d854ba9061f",
  "api_key_prefix": "pe_project__37bc",
  "created_at": "2026-10-14T11:14:56.223966"
}
```

> [!IMPORTANT]
> **Tenant Authentication**: All tenant-scoped endpoints (`/plans`, `/payments/*`, `/entitlements/*`, `/apps/{app_id}/*`) require the `X-API-Key` HTTP header.
> The engine ensures strict multi-tenant isolation: an API key issued to `project_alpha` cannot query or manipulate resources belonging to `project_beta` (HTTP 403 Forbidden).

#### API Key Rotation
If a key is ever compromised, apps can rotate their key instantly:
```http
POST /api/v1/apps/project_alpha/rotate-key
X-API-Key: pe_project__37bc3b910c49b0a955a9a3431b7e5d854ba9061f
```

### 2. Configure Per-App Gateway Credentials (Encrypted)
Each project brings its own merchant account. Secrets are encrypted at rest using AES-256 before being written to SQLite/D1.

```http
POST /api/v1/apps/project_alpha/gateways
X-API-Key: pe_project__37bc3b910c49b0a955a9a3431b7e5d854ba9061f
Content-Type: application/json

{
  "gateway": "RAZORPAY",
  "credentials": {
    "key_id": "rzp_live_YourKeyHere",

    "key_secret": "YourSecretHere",
    "webhook_secret": "whsec_YourWebhookSecret"
  },
  "is_active": true
}
```

### 3. Manage Dynamic Plan Catalog
Plans are managed in the payment engine as the single source of financial truth.

```http
POST /api/v1/plans
X-API-Key: pe_project__37bc3b910c49b0a955a9a3431b7e5d854ba9061f
Content-Type: application/json

{
  "id": "pro_30d",
  "app_id": "project_alpha",
  "name": "Pro 30 Days Pass",
  "amount": 999.00,
  "currency": "INR",
  "duration_days": 30
}
```

Client apps query active plans to display current pricing:
```http
GET /api/v1/plans?app_id=project_alpha
X-API-Key: pe_project__37bc3b910c49b0a955a9a3431b7e5d854ba9061f
```

### 4. Initiate Payment (Normalized Checkout Response)
The client frontend asks to purchase a plan using their preferred gateway:

```http
POST /api/v1/payments/create
X-API-Key: pe_project__37bc3b910c49b0a955a9a3431b7e5d854ba9061f
Content-Type: application/json

{
  "app_id": "project_alpha",
  "user_id": "user_101",
  "plan_id": "pro_30d",
  "gateway": "RAZORPAY",
  "return_url": "https://myapp.com/billing/success",
  "cancel_url": "https://myapp.com/billing/cancel"
}
```

**Normalized Response:**
```json
{
  "payment_id": "pay_c465271e7d5f47de8c45",
  "app_id": "project_alpha",
  "user_id": "user_101",
  "plan_id": "pro_30d",
  "amount": 999.0,
  "currency": "INR",
  "gateway": "RAZORPAY",
  "status": "PENDING",
  "checkout": {
    "checkout_type": "MODAL",
    "gateway_order_id": "order_rzp_...",
    "redirect_url": null,
    "public_key": "rzp_live_...",
    "additional_params": {
      "amount": 99900,
      "currency": "INR",
      "name": "Pro 30 Days Pass"
    }
  }
}
```
- If `checkout_type == "MODAL"` (Razorpay): Launch Razorpay Checkout Modal using `public_key` and `gateway_order_id`.
- If `checkout_type == "REDIRECT"` (Stripe / PayPal): Redirect browser to `redirect_url`.

### 5. Verify Payment
Synchronous verification callback from checkout:
```http
POST /api/v1/payments/verify
X-API-Key: pe_project__37bc3b910c49b0a955a9a3431b7e5d854ba9061f
Content-Type: application/json

{
  "app_id": "project_alpha",
  "payment_id": "pay_c465271e7d5f47de8c45",
  "gateway": "RAZORPAY",
  "payload": {
    "razorpay_order_id": "order_rzp_...",
    "razorpay_payment_id": "pay_OEZkXyZ...",
    "razorpay_signature": "9ef8a1c9..."
  }
}
```

### 6. Gateway Webhook Listener (Source of Truth)
Configure in gateway dashboards (segregated by gateway and app tenant). Webhooks are authenticated via the gateway's HMAC signature directly and do **not** require an API key:
- URL: `https://payments.yourdomain.com/api/v1/webhooks/RAZORPAY/project_alpha`
- URL: `https://payments.yourdomain.com/api/v1/webhooks/STRIPE/project_alpha`
- URL: `https://payments.yourdomain.com/api/v1/webhooks/PAYPAL/project_alpha`

### 7. Client App Access Check
Client apps check if a user currently has active access and how many days are left:
```http
GET /api/v1/entitlements/check?app_id=project_alpha&user_id=user_101
X-API-Key: pe_project__37bc3b910c49b0a955a9a3431b7e5d854ba9061f
```

**Response:**
```json
{
  "has_active_access": true,
  "app_id": "project_alpha",
  "user_id": "user_101",
  "plan_id": "pro_30d",
  "starts_at": "2026-10-14T02:39:00",
  "expires_at": "2026-11-13T02:39:00",
  "days_remaining": 30
}
```

---

## 🌿 Admin Dashboard & Control Center

The engine features a built-in, lightweight SPA dashboard styled with a calming light green theme. It is served directly by FastAPI under `/admin` (zero npm or Node.js build dependencies required).

### Accessing the Dashboard:
1. Start the server: `uvicorn app.main:app --reload --port 8000`
2. Open in your browser: `http://localhost:8000/admin` (or `http://localhost:8000/`)

### Authentication & Whitelist Workflow:
1. Configure allowed administrator emails in `.env`:
   ```env
   ADMIN_EMAILS="admin@example.com,owner@example.com"
   JWT_SECRET_KEY="your-jwt-secret-key-change-in-production"
   JWT_EXPIRE_HOURS=24
   ```
2. **First-time setup**: Entering a whitelisted email prompts for administrator name and password creation.
3. **Daily Login**: Returning admins enter their password and receive a 24-hour cryptographically signed JWT (`HS256`).
4. **Security & Whitelist Enforcement**: Emails outside `ADMIN_EMAILS` are rejected. If an admin is removed from `.env`, their JWT token is immediately revoked upon next request.

### Control Center Capabilities:
- **Tenant Apps (`/apps`)**: Only admins can onboard new client applications. Admins can rotate client API keys directly without needing the old secret key.
- **Dynamic Plan Catalog (`/plans`)**: Create, edit pricing, validity duration, and toggle active status.
- **Payments & Orders (`/payments`)**: Live transaction feed with status pills, filtering by gateway, app, and user ID.
- **User Entitlements (`/entitlements`)**: View and modify prepaid validity windows and access status (`ACTIVE`, `EXPIRED`, `REVOKED`).
- **Gateway Configs (`/app-gateway-configs`)**: Manage per-tenant merchant configurations.
- **Pagination & Filters**: Server-side pagination and real-time search across all modules.

---

## ☁️ Cloudflare Workers & D1 Deployment


The engine supports deployment to **Cloudflare Python Workers** using native **Cloudflare D1 bindings (`env.DB`)**:

### 1. Initialize Cloudflare D1 Tables
Use Wrangler to provision the schema in your Cloudflare D1 database:
```powershell
# Create the database in Cloudflare (if not already created)
npx wrangler d1 create payments_db

# Execute the schema DDL against your remote D1 database
npx wrangler d1 execute payments_db --file=schema.sql --remote
```

### 2. Configure `wrangler.toml`
Update `database_id` in `wrangler.toml` with your Cloudflare D1 database UUID.

### 3. Run Locally with Wrangler or Deploy to Cloudflare Edge
```powershell
# Test locally with Wrangler
npx wrangler dev

# Deploy to Cloudflare global network
npx wrangler deploy
```

---

## 🧪 Running Verification Tests
```powershell
# Run end-to-end service lifecycle test (Local SQLite)
.\venv\Scripts\python.exe test_engine.py

# Run Cloudflare D1 native integration test
.\venv\Scripts\python.exe test_d1_engine.py

# Run FastAPI HTTP integration test
.\venv\Scripts\python.exe test_api_endpoints.py
```

