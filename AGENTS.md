# AGENTS.md — Payments Engine Guidelines

Welcome! This document provides AI agents and developers with a clear, concise guide to understanding, maintaining, and extending this codebase.

---

## 1. Project Overview & Philosophy

**Payments Engine** is a multi-tenant, multi-gateway payment orchestration backend built with **Python 3.10+** and **FastAPI**.

### Core Tenets:
1. **Prepaid Access Model (No Autopay / No E-mandates)**:
   - Payments are strictly one-time transactions granting access for a fixed validity window (`starts_at`, `expires_at`).
   - Renewals extend the `expires_at` date: $\text{new\_expiry} = \max(\text{now}(), \text{current\_expiry}) + \text{plan.duration\_days}$.
2. **Dynamic Plan Catalog**:
   - The engine is the single source of truth for financial pricing (`amount`, `currency`, `duration_days`).
   - Client apps define feature capabilities locally (e.g., quotas, doubt support) and map them to `plan_id`.
3. **Multi-Tenancy with BYO Credentials**:
   - Multiple client apps (`project_alpha`, `project_beta`) use the same engine.
   - Each app brings its own merchant accounts (Razorpay, Stripe, PayPal).
   - Sensitive credentials are encrypted at rest using AES-256 (Fernet).
4. **Normalized Frontend Contract**:
   - Client frontends call `POST /api/v1/payments/create` and receive a standard payload with `checkout_type` (`MODAL` for popups like Razorpay, `REDIRECT` for hosted checkout like Stripe/PayPal).

---

## 2. Directory Layout & Layered Architecture

Strict separation of concerns must be maintained across all layers:

```text
app/
├── core/             # Configuration, DB engine/session, Fernet security, DI providers
├── domain/           # SQLAlchemy 2.0 ORM models (Database Tables)
├── dto/              # Pydantic v2 schemas for Request/Response validation
├── repositories/     # Data access layer (Generic BaseRepository + specialized repos)
├── gateways/         # Adapter pattern (interface, factory, and concrete gateways)
├── services/         # Pure business logic, orchestration, and atomic transactions
└── controllers/      # Thin FastAPI routers (HTTP endpoints & dependency injection only)
```

### Layer Rules:
- **Controllers**: NEVER contain business logic, database queries, or external HTTP calls. Only parse requests, inject services via `Depends()`, and return DTOs.
- **Services**: Contain all domain logic, transaction commits, credential decryption, and entitlement calculations.
- **Repositories**: Handle DB queries. Must inherit from `BaseRepository[ModelType]` to leverage generic CRUD methods (`get_by_id`, `get_all`, `create`, `update`, `delete`).
- **DTOs**: Ensure strict boundary typing between external HTTP APIs and internal domain objects.

---

## 3. Domain Model Reference

| Entity | Table Name | Purpose |
| :--- | :--- | :--- |
| `App` | `apps` | Tenant application identifier (`id`, `name`). |
| `AppGatewayConfig` | `app_gateway_configs` | Stores per-tenant encrypted gateway API keys and webhook secrets. |
| `Plan` | `plans` | Blueprint for pricing and validity (`amount`, `currency`, `duration_days`). |
| `Payment` | `payments` | Records order/payment lifecycle (`PENDING` $\rightarrow$ `SUCCESS` / `FAILED`). |
| `UserEntitlement` | `user_entitlements` | Active access state for a user (`starts_at`, `expires_at`, `status`). |

---

## 4. Payment Gateway Extensibility (Adapter + Factory)

To add a new payment gateway (e.g., LemonSqueezy, Square):
1. **Define in Enum**: Add the gateway to `GatewayType` in `app/domain/enums.py`.
2. **Create Adapter**: Create `app/gateways/<name>_gateway.py` implementing `PaymentGatewayInterface`:
   - `create_order(...) -> NormalizedCheckoutData`
   - `verify_payment(payload) -> bool`
   - `parse_webhook(raw_body: bytes, headers) -> dict`
3. **Register in Factory**: Add the instantiation branch in `PaymentGatewayFactory.get_gateway()` (`app/gateways/factory.py`).

---

## 5. Critical Technical Constraints for Agents

1. **Webhook Raw Body Preservation**:
   - Payment gateways (especially Razorpay and Stripe) calculate HMAC signatures against the raw binary HTTP payload.
   - In webhook controllers, always read `await request.body()` as raw `bytes`. Never pass a pre-parsed JSON dict to signature validators.
2. **Encryption Key Requirement**:
   - `ENCRYPTION_KEY` in `.env` must be a valid 32 url-safe base64-encoded Fernet key.
   - Generate via: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
3. **Database Compatibility**:
   - The engine uses async SQLAlchemy (`aiosqlite` for local development).
   - Keep SQL statements compatible with standard SQLite / Cloudflare D1.

---

## 6. Developer Commands

All commands should run inside the virtual environment:

```powershell
# Activate Virtual Environment (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# Start Local API Server with Hot Reload
uvicorn app.main:app --reload --port 8000

# Run End-to-End Service Layer Verification
python test_engine.py

# Run FastAPI HTTP Route Integration Test
python test_api_endpoints.py
```
