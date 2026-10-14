import asyncio
import os
import sqlite3
import sys
from typing import Any, List

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.core.d1_session import D1Session
from app.services.app_service import AppService
from app.services.plan_service import PlanService
from app.services.payment_service import PaymentService
from app.services.entitlement_service import EntitlementService
from app.dto.app_dto import CreateAppRequest, ConfigureGatewayRequest
from app.dto.plan_dto import CreatePlanRequest
from app.dto.payment_dto import CreatePaymentRequest, VerifyPaymentRequest
from app.domain.enums import GatewayType

class MockD1PreparedStatement:
    def __init__(self, conn: sqlite3.Connection, sql: str, params: list = None):
        self.conn = conn
        self.sql = sql
        self.params = params or []

    def bind(self, *params):
        return MockD1PreparedStatement(self.conn, self.sql, list(params))

    async def all(self):
        cursor = self.conn.cursor()
        cursor.execute(self.sql, self.params)
        cols = [col[0] for col in cursor.description] if cursor.description else []
        rows = [dict(zip(cols, row)) for row in cursor.fetchall()]
        return {"results": rows, "success": True}

    async def run(self):
        cursor = self.conn.cursor()
        cursor.execute(self.sql, self.params)
        self.conn.commit()
        return {"success": True, "meta": {"changes": cursor.rowcount}}

class MockD1Database:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def prepare(self, sql: str):
        return MockD1PreparedStatement(self.conn, sql)

    async def batch(self, statements: List[MockD1PreparedStatement]):
        for stmt in statements:
            await stmt.run()
        return [{"success": True}]


async def run_d1_verification():
    print("=" * 60)
    print("Testing Cloudflare D1 Native Adapter Integration")
    print("=" * 60)

    # 1. Initialize SQLite connection with schema.sql
    raw_conn = sqlite3.connect(":memory:")
    with open("schema.sql", "r") as f:
        raw_conn.executescript(f.read())

    # 2. Wrap in Mock Cloudflare D1 binding
    d1_db = MockD1Database(raw_conn)
    session = D1Session(d1_db)

    app_service = AppService(session)
    plan_service = PlanService(session)
    payment_service = PaymentService(session)
    entitlement_service = EntitlementService(session)

    # 3. Test App Onboarding on D1
    print("\n[1] Creating App Tenant on D1...")
    app, api_key = await app_service.create_app(CreateAppRequest(id="cf_tenant", name="Cloudflare Worker App"))
    print(f"    App created via D1: {app.id} ({app.name}) | Key Prefix: {app.api_key_prefix}")
    print(f"    Secret API Key: {api_key}")

    # Verify lookup by API key
    lookup = await app_service.get_app_by_api_key(api_key)
    assert lookup is not None and lookup.id == "cf_tenant"
    print("    Verified lookup by API key successfully.")

    # 4. Test Gateway Configuration on D1 (with AES-256 encrypted credentials)
    print("\n[2] Storing Encrypted Gateway Credentials on D1...")
    config = await app_service.configure_gateway(
        app_id="cf_tenant",
        req=ConfigureGatewayRequest(
            gateway=GatewayType.RAZORPAY,
            credentials={
                "key_id": "rzp_d1_test_key",
                "key_secret": "rzp_d1_test_secret",
                "webhook_secret": "whsec_d1_secret"
            }
        )
    )
    print(f"    Gateway {config.gateway} configured on D1 (is_active={config.is_active}).")

    # 5. Test Plan Creation on D1
    print("\n[3] Creating Dynamic Pricing Plan on D1...")
    plan = await plan_service.create_plan(
        CreatePlanRequest(
            id="d1_annual",
            app_id="cf_tenant",
            name="Annual Access Pass",
            amount=2999.00,
            currency="INR",
            duration_days=365
        )
    )
    print(f"    Plan created via D1: {plan.id} | INR {plan.amount} | {plan.duration_days} days")

    # 6. Test Payment Order Creation on D1
    print("\n[4] Initiating Payment Order via D1...")
    payment = await payment_service.initiate_payment(
        CreatePaymentRequest(
            app_id="cf_tenant",
            user_id="user_cf_1",
            plan_id="d1_annual",
            gateway=GatewayType.RAZORPAY
        )
    )
    print(f"    Payment order created on D1: {payment.payment_id} (Status: {payment.status})")

    # 7. Test Payment Verification & Entitlement Fulfillment on D1
    print("\n[5] Verifying Payment & Granting Entitlement on D1...")
    import hmac, hashlib
    msg = f"{payment.checkout.gateway_order_id}|pay_d1_test_capture".encode()
    valid_sig = hmac.new("rzp_d1_test_secret".encode(), msg, hashlib.sha256).hexdigest()

    verify_res = await payment_service.verify_payment(
        VerifyPaymentRequest(
            app_id="cf_tenant",
            payment_id=payment.payment_id,
            gateway=GatewayType.RAZORPAY,
            payload={
                "razorpay_order_id": payment.checkout.gateway_order_id,
                "razorpay_payment_id": "pay_d1_test_capture",
                "razorpay_signature": valid_sig
            }
        )
    )
    print(f"    Verification valid: {verify_res.is_valid}")
    print(f"    Payment status: {verify_res.status}")
    print(f"    Access expires at: {verify_res.expires_at}")

    # 8. Test Entitlement Access Query on D1
    print("\n[6] Checking User Entitlement Access on D1...")
    access = await entitlement_service.check_access(app_id="cf_tenant", user_id="user_cf_1")
    print(f"    Has active access: {access.has_active_access}")
    print(f"    Active plan: {access.plan_id}")
    print(f"    Days remaining: {access.days_remaining} days")

    assert access.has_active_access is True
    assert access.plan_id == "d1_annual"
    assert access.days_remaining >= 364

    print("\n" + "=" * 60)
    print("ALL CLOUDFLARE D1 TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(run_d1_verification())
