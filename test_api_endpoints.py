import asyncio
import os
import sys
import uuid
import httpx
import hmac
import hashlib

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.core.database import init_db
from app.main import app

async def test_api():
    await init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        print("\n" + "=" * 60)
        print("Starting FastAPI End-to-End Route & Admin Auth Tests")
        print("=" * 60)

        # 1. Health check & Admin Dashboard Static HTML
        res = await client.get("/")
        print("\n[1] GET / (Health Check)")
        print("    Status:", res.status_code, res.json())
        assert res.status_code == 200

        res_admin_html = await client.get("/admin", follow_redirects=True)
        print("    GET /admin (Static Dashboard HTML) ->", res_admin_html.status_code)
        assert res_admin_html.status_code == 200
        assert "Payments Engine" in res_admin_html.text

        # 2. Admin Whitelist Check
        print("\n[2] Testing Admin Email Whitelist Check")
        # 2A: Non-whitelisted email
        res = await client.post("/api/v1/admin/auth/check-email", json={"email": "hacker@intruder.com"})
        print("    Check non-whitelisted email ->", res.status_code, res.json())
        assert res.status_code == 200
        assert res.json()["allowed"] is False

        # 2B: Whitelisted email
        admin_email = "admin@example.com"
        res = await client.post("/api/v1/admin/auth/check-email", json={"email": admin_email})
        print(f"    Check whitelisted email '{admin_email}' ->", res.status_code, res.json())
        assert res.status_code == 200
        assert res.json()["allowed"] is True

        # 3. Admin Setup or Login
        print("\n[3] Admin Setup & Login")
        admin_pwd = "SuperSecretAdminPassword123!"
        if not res.json()["exists"]:
            # First time setup
            res = await client.post("/api/v1/admin/auth/setup", json={
                "name": "Super Admin",
                "email": admin_email,
                "password": admin_pwd
            })
            print("    Admin setup ->", res.status_code)
            assert res.status_code == 201
            admin_token = res.json()["access_token"]
        else:
            # Login
            res = await client.post("/api/v1/admin/auth/login", json={
                "email": admin_email,
                "password": admin_pwd
            })
            print("    Admin login ->", res.status_code)
            assert res.status_code == 200
            admin_token = res.json()["access_token"]

        assert admin_token is not None
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        # Verify /me endpoint
        res = await client.get("/api/v1/admin/auth/me", headers=admin_headers)
        assert res.status_code == 200
        print("    GET /api/v1/admin/auth/me ->", res.json()["email"], f"({res.json()['name']})")

        # 4. App Creation Security: Unauthenticated or Client attempt -> 401
        run_id = uuid.uuid4().hex[:6]
        app_alpha_id = f"app_alpha_{run_id}"
        app_beta_id = f"app_beta_{run_id}"

        print("\n[4] App Onboarding Protection (Admin Only)")
        # Unauthenticated call to admin create app
        res = await client.post("/api/v1/admin/apps", json={"id": app_alpha_id, "name": "Alpha App"})
        print("    POST /api/v1/admin/apps without admin token ->", res.status_code)
        assert res.status_code == 401

        # 5. Admin Onboards Tenant Apps
        print(f"\n[5] POST /api/v1/admin/apps by Admin (Onboard '{app_alpha_id}' & '{app_beta_id}')")
        res = await client.post("/api/v1/admin/apps", headers=admin_headers, json={"id": app_alpha_id, "name": "Alpha App"})
        assert res.status_code == 201
        alpha_api_key = res.json()["api_key"]
        print("    Alpha App created! Prefix:", res.json()["api_key_prefix"], "Key:", alpha_api_key)

        res = await client.post("/api/v1/admin/apps", headers=admin_headers, json={"id": app_beta_id, "name": "Beta App"})
        assert res.status_code == 201
        beta_api_key = res.json()["api_key"]
        print("    Beta App created! Prefix:", res.json()["api_key_prefix"], "Key:", beta_api_key)

        # 6. Admin Paginated List Apps
        print("\n[6] GET /api/v1/admin/apps?page=1&page_size=5 (Admin Paginated Listing)")
        res = await client.get("/api/v1/admin/apps?page=1&page_size=5", headers=admin_headers)
        print("    Status:", res.status_code)
        assert res.status_code == 200
        paginated_data = res.json()
        assert "items" in paginated_data and "pagination" in paginated_data
        print(f"    Total apps in system: {paginated_data['pagination']['total_records']}")

        # 7. Security: Missing / Invalid X-API-Key and Cross-Tenant Rejection
        print("\n[7] Client Security & Tenant Isolation Tests")
        # Missing key -> 401
        res = await client.get(f"/api/v1/plans?app_id={app_alpha_id}")
        assert res.status_code == 401
        # Invalid key -> 401
        res = await client.get(f"/api/v1/plans?app_id={app_alpha_id}", headers={"X-API-Key": "pe_bad_key_123"})
        assert res.status_code == 401
        # Beta key accessing Alpha resources -> 403 Forbidden
        res = await client.get(f"/api/v1/plans?app_id={app_alpha_id}", headers={"X-API-Key": beta_api_key})
        assert res.status_code == 403

        # 8. Configure Gateways for Alpha as a list of records in a single transaction
        # 8A0: Validation - missing required gateway credential (missing key_secret for RAZORPAY)
        res_bad_creds = await client.post(
            f"/api/v1/apps/{app_alpha_id}/gateways",
            headers={"X-API-Key": alpha_api_key},
            json=[
                {
                    "gateway": "RAZORPAY",
                    "credentials": {"key_id": "only_key_id"}
                }
            ]
        )
        assert res_bad_creds.status_code == 400
        assert "Invalid credentials for gateway 'RAZORPAY'" in res_bad_creds.json()["detail"]
        assert "Missing required keys: ['key_secret']" in res_bad_creds.json()["detail"]
        print("    Validation - Missing gateway key rejected -> 400 with readable detail:", res_bad_creds.json()["detail"])

        # 8A: Validation - duplicate gateway error
        res_dup = await client.post(
            f"/api/v1/apps/{app_alpha_id}/gateways",
            headers={"X-API-Key": alpha_api_key},
            json=[
                {
                    "gateway": "RAZORPAY",
                    "credentials": {"key_id": "k1", "key_secret": "s1"}
                },
                {
                    "gateway": "RAZORPAY",
                    "credentials": {"key_id": "k2", "key_secret": "s2"}
                }
            ]
        )
        assert res_dup.status_code == 400
        print("    Validation - Duplicate gateway rejected -> 400:", res_dup.json()["detail"])

        # 8B: Validation - empty list error
        res_empty = await client.post(
            f"/api/v1/apps/{app_alpha_id}/gateways",
            headers={"X-API-Key": alpha_api_key},
            json=[]
        )
        assert res_empty.status_code == 400
        print("    Validation - Empty list rejected -> 400:", res_empty.json()["detail"])

        # 8C: Successful batch insertion as list of records
        res = await client.post(
            f"/api/v1/apps/{app_alpha_id}/gateways",
            headers={"X-API-Key": alpha_api_key},
            json=[
                {
                    "gateway": "RAZORPAY",
                    "credentials": {
                        "key_id": "rzp_test_Sample123",
                        "key_secret": "SampleSecret456",
                        "webhook_secret": "whsec_Sample789"
                    }
                },
                {
                    "gateway": "STRIPE",
                    "credentials": {
                        "api_key": "sk_test_SampleStripeKey123",
                        "webhook_secret": "whsec_SampleStripe456"
                    }
                }
            ]
        )
        assert res.status_code == 200
        assert isinstance(res.json(), list)
        assert len(res.json()) == 2
        print("    Batch gateway configuration succeeded! Gateways configured:", [g["gateway"] for g in res.json()])

        # 8D: Admin Direct Gateway Config Creation (POST /api/v1/admin/gateway-configs)
        print("\n[8D] POST /api/v1/admin/gateway-configs (Admin Direct Config Creation)")
        res_direct = await client.post(
            "/api/v1/admin/gateway-configs",
            headers=admin_headers,
            json={
                "app_id": app_beta_id,
                "gateway": "PAYPAL",
                "credentials": {
                    "client_id": "paypal_client_123",
                    "client_secret": "paypal_secret_456"
                },
                "is_active": True
            }
        )
        assert res_direct.status_code == 200
        assert len(res_direct.json()) == 1
        assert res_direct.json()[0]["gateway"] == "PAYPAL"
        print("    Admin direct gateway config created via POST /api/v1/admin/gateway-configs -> OK")

        # 9. Create Plan for Alpha with Optional Metadata
        print("\n[9] POST /api/v1/plans (Client Create Dynamic Plan with Metadata)")
        plan_id = f"plan_{run_id}"
        res = await client.post(
            "/api/v1/plans",
            headers={"X-API-Key": alpha_api_key},
            json={
                "id": plan_id,
                "app_id": app_alpha_id,
                "name": "Alpha 30-Day Pass",
                "amount": 599.00,
                "currency": "INR",
                "duration_days": 30,
                "metadata": {
                    "tier": "gold",
                    "discount_code": "ALPHA_FIRST"
                }
            }
        )
        assert res.status_code == 201
        assert res.json()["metadata"]["tier"] == "gold"
        print("    Plan created with metadata ->", res.json()["metadata"])

        # 10. List Plans (Client scoped, Admin paginated cross-tenant)
        print("\n[10] Plans Listing: Client & Admin")
        # Client listing (scoped to Alpha)
        res_client = await client.get(f"/api/v1/plans?app_id={app_alpha_id}", headers={"X-API-Key": alpha_api_key})
        assert res_client.status_code == 200
        assert isinstance(res_client.json(), list)

        # Admin paginated listing
        res_admin = await client.get("/api/v1/admin/plans?page=1&page_size=10", headers=admin_headers)
        assert res_admin.status_code == 200
        assert "items" in res_admin.json() and "pagination" in res_admin.json()
        print("    Admin plans pagination:", res_admin.json()["pagination"])

        # 11. Create & Verify Payment Order with Optional Metadata
        print("\n[11] Payment Creation & Verification Lifecycle (Client API with Metadata)")
        user_id = f"user_{run_id}"
        res = await client.post(
            "/api/v1/payments/create",
            headers={"X-API-Key": alpha_api_key},
            json={
                "app_id": app_alpha_id,
                "user_id": user_id,
                "plan_id": plan_id,
                "gateway": "RAZORPAY",
                "metadata": {
                    "customer_tier": "vip",
                    "referral": "partner_blog"
                }
            }
        )
        assert res.status_code == 201
        pay_order = res.json()
        assert pay_order["metadata"]["customer_tier"] == "vip"
        print("    Payment created with metadata ->", pay_order["metadata"])
        payment_id = pay_order["payment_id"]
        gateway_order_id = pay_order["checkout"]["gateway_order_id"]

        msg = f"{gateway_order_id}|pay_test_{run_id}".encode()
        valid_sig = hmac.new("SampleSecret456".encode(), msg, hashlib.sha256).hexdigest()
        res_verify = await client.post(
            "/api/v1/payments/verify",
            headers={"X-API-Key": alpha_api_key},
            json={
                "app_id": app_alpha_id,
                "payment_id": payment_id,
                "gateway": "RAZORPAY",
                "payload": {
                    "razorpay_order_id": gateway_order_id,
                    "razorpay_payment_id": f"pay_test_{run_id}",
                    "razorpay_signature": valid_sig
                }
            }
        )
        assert res_verify.status_code == 200
        assert res_verify.json()["is_valid"] is True

        # 12. Check Entitlements (Client check & Admin paginated list)
        print("\n[12] Entitlements Access & Admin Pagination")
        res_check = await client.get(
            f"/api/v1/entitlements/check?app_id={app_alpha_id}&user_id={user_id}",
            headers={"X-API-Key": alpha_api_key}
        )
        assert res_check.status_code == 200
        assert res_check.json()["has_active_access"] is True

        res_ent_admin = await client.get("/api/v1/admin/entitlements?page=1&page_size=10", headers=admin_headers)
        assert res_ent_admin.status_code == 200
        assert "items" in res_ent_admin.json()

        # 12B. Filtered Pagination Tests across all modules for Admin
        print("\n[12B] Testing Filtered Pagination queries for Admin")
        res_apps_filter = await client.get(f"/api/v1/admin/apps?page=1&page_size=10&search=alpha", headers=admin_headers)
        assert res_apps_filter.status_code == 200
        assert res_apps_filter.json()["pagination"]["total_records"] >= 1
        print("    Filtered Apps (search=alpha) -> OK, total:", res_apps_filter.json()["pagination"]["total_records"])

        res_plans_filter = await client.get(f"/api/v1/admin/plans?page=1&page_size=10&app_id={app_alpha_id}&search=Alpha", headers=admin_headers)
        assert res_plans_filter.status_code == 200
        assert res_plans_filter.json()["pagination"]["total_records"] >= 1
        print("    Filtered Plans (app_id + search) -> OK, total:", res_plans_filter.json()["pagination"]["total_records"])

        res_payments_filter = await client.get(f"/api/v1/admin/payments?page=1&page_size=10&app_id={app_alpha_id}&status=SUCCESS", headers=admin_headers)
        assert res_payments_filter.status_code == 200
        assert res_payments_filter.json()["pagination"]["total_records"] >= 1
        print("    Filtered Payments (app_id + status) -> OK, total:", res_payments_filter.json()["pagination"]["total_records"])

        res_ents_filter = await client.get(f"/api/v1/admin/entitlements?page=1&page_size=10&app_id={app_alpha_id}&search={user_id}", headers=admin_headers)
        assert res_ents_filter.status_code == 200
        assert res_ents_filter.json()["pagination"]["total_records"] >= 1
        print("    Filtered Entitlements (app_id + search) -> OK, total:", res_ents_filter.json()["pagination"]["total_records"])

        res_configs_filter = await client.get(f"/api/v1/admin/gateway-configs?page=1&page_size=10&app_id={app_alpha_id}&gateway=RAZORPAY", headers=admin_headers)
        assert res_configs_filter.status_code == 200
        assert res_configs_filter.json()["pagination"]["total_records"] >= 1
        print("    Filtered Gateway Configs (app_id + gateway) -> OK, total:", res_configs_filter.json()["pagination"]["total_records"])

        # 13. Admin Record Editing (Update Plan & Update Payment)
        print("\n[13] Admin Record Editing (PUT /api/v1/admin/plans/{id} & PUT /api/v1/admin/payments/{id})")
        res_update_plan = await client.put(
            f"/api/v1/admin/plans/{plan_id}",
            headers=admin_headers,
            json={"name": "Alpha 30-Day Pass (PROMO)", "amount": 499.00}
        )
        assert res_update_plan.status_code == 200
        assert res_update_plan.json()["name"] == "Alpha 30-Day Pass (PROMO)"
        assert res_update_plan.json()["amount"] == 499.00

        res_update_payment = await client.put(
            f"/api/v1/admin/payments/{payment_id}",
            headers=admin_headers,
            json={"metadata": {"reconciled": True, "audited_by": "admin"}}
        )
        assert res_update_payment.status_code == 200
        assert res_update_payment.json()["metadata"]["reconciled"] is True
        print("    Admin updated payment metadata -> OK")

        # 14. Admin Key Rotation (Without needing client key)
        print("\n[14] Admin Key Rotation (POST /api/v1/admin/apps/{app_id}/rotate-key)")
        res_rot = await client.post(
            f"/api/v1/admin/apps/{app_alpha_id}/rotate-key",
            headers=admin_headers
        )
        assert res_rot.status_code == 200
        new_key = res_rot.json()["api_key"]
        assert new_key != alpha_api_key

        # Verify old key no longer works
        res_old_check = await client.get(
            f"/api/v1/plans?app_id={app_alpha_id}",
            headers={"X-API-Key": alpha_api_key}
        )
        assert res_old_check.status_code == 401

        # Verify new key works
        res_new_check = await client.get(
            f"/api/v1/plans?app_id={app_alpha_id}",
            headers={"X-API-Key": new_key}
        )
        assert res_new_check.status_code == 200
        print("    Admin key rotation succeeded & verified!")

        # 15. Client Self-Service Key Rotation
        print("\n[15] Client Self-Service Key Rotation (POST /api/v1/apps/{app_id}/rotate-key)")
        res_client_rot = await client.post(
            f"/api/v1/apps/{app_beta_id}/rotate-key",
            headers={"X-API-Key": beta_api_key}
        )
        assert res_client_rot.status_code == 200
        new_beta_key = res_client_rot.json()["api_key"]
        assert new_beta_key != beta_api_key

        # Old beta key fails
        res_beta_old = await client.get(f"/api/v1/apps/me", headers={"X-API-Key": beta_api_key})
        assert res_beta_old.status_code == 401

        # New beta key succeeds
        res_beta_new = await client.get(f"/api/v1/apps/me", headers={"X-API-Key": new_beta_key})
        assert res_beta_new.status_code == 200
        assert res_beta_new.json()["id"] == app_beta_id
        print("    Client self-service key rotation succeeded & verified!")

        print("\n" + "=" * 60)
        print("ALL FASTAPI ROUTE & ADMIN DASHBOARD TESTS PASSED!")
        print("=" * 60)

if __name__ == "__main__":
    asyncio.run(test_api())
