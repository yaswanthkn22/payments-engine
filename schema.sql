-- ========================================================================
-- Payments Engine Schema for Cloudflare D1 & SQLite
-- ========================================================================

-- Enable Foreign Key constraints in SQLite
PRAGMA foreign_keys = ON;

-- 1. App Tenants
CREATE TABLE IF NOT EXISTS apps (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    api_key_hash TEXT NOT NULL UNIQUE,
    api_key_prefix TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_apps_api_key_hash ON apps(api_key_hash);

-- 2. Per-App Encrypted Gateway Credentials
CREATE TABLE IF NOT EXISTS app_gateway_configs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id TEXT NOT NULL,
    gateway TEXT NOT NULL,
    encrypted_credentials TEXT NOT NULL,
    is_active BOOLEAN DEFAULT 1,
    FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE,
    CONSTRAINT uq_app_gateway UNIQUE (app_id, gateway)
);

-- 3. Dynamic Plan Catalog
CREATE TABLE IF NOT EXISTS plans (
    id TEXT PRIMARY KEY,
    app_id TEXT NOT NULL,
    name TEXT NOT NULL,
    amount REAL NOT NULL,
    currency TEXT DEFAULT 'INR',
    duration_days INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT 1,
    metadata TEXT DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE
);

-- 4. Financial Transactions & Payment Orders
CREATE TABLE IF NOT EXISTS payments (
    id TEXT PRIMARY KEY,
    app_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    gateway TEXT NOT NULL,
    amount REAL NOT NULL,
    currency TEXT DEFAULT 'INR',
    gateway_order_id TEXT,
    gateway_payment_id TEXT,
    status TEXT DEFAULT 'PENDING',
    metadata TEXT DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE,
    FOREIGN KEY (plan_id) REFERENCES plans(id) ON DELETE CASCADE
);

-- 5. User Entitlements (Prepaid Validity Window)
CREATE TABLE IF NOT EXISTS user_entitlements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    starts_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE,
    FOREIGN KEY (plan_id) REFERENCES plans(id) ON DELETE CASCADE,
    CONSTRAINT uq_app_user_entitlement UNIQUE (app_id, user_id)
);

-- 6. Performance Indexes
CREATE INDEX IF NOT EXISTS idx_payments_user ON payments(app_id, user_id);
CREATE INDEX IF NOT EXISTS idx_payments_order ON payments(gateway_order_id);
CREATE INDEX IF NOT EXISTS idx_plans_lookup ON plans(app_id, is_active);
CREATE INDEX IF NOT EXISTS idx_entitlements_access ON user_entitlements(app_id, user_id, status);

-- 7. Admin Users (Dashboard Access)
CREATE TABLE IF NOT EXISTS admins (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    password_salt TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_admins_email ON admins(email);

