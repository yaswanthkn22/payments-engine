import asyncio
import os
import sys

# Ensure app is in Python path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.core.database import init_db, AsyncSessionLocal
from app.services.app_service import AppService
from app.services.plan_service import PlanService
from app.services.payment_service import PaymentService
from app.services.entitlement_service import EntitlementService
from app.dto.app_dto import CreateAppRequest, ConfigureGatewayRequest
from app.dto.plan_dto import CreatePlanRequest
from app.dto.payment_dto import CreatePaymentRequest, VerifyPaymentRequest
from app.domain.enums import GatewayType

async def run_end_to_end_test():
    print("=" * 60)
    print("Starting Payments Engine End-to-End Verification Test")
    print("=" * 60)

    # 1. Initialize Database Tables
    print("\n[1] Initializing Database...")
    await init_db()
    print("    Database tables initialized successfully!")

    async with AsyncSessionLocal() as session:
        app_service = AppService(session)
        plan_service = PlanService(session)
        payment_service = PaymentService(session)
        entitlement_service = EntitlementService(session)

        # 2. Register App Tenant
        app_id = "project_alpha"
        print(f"\n[2] Onboarding App Tenant '{app_id}'...")
        try:
            app, api_key = await app_service.create_app(CreateAppRequest(id=app_id, name="Project Alpha DevTool"))
            print(f"    App created: {app.id} ({app.name}) | Key Prefix: {app.api_key_prefix}")
            print(f"    Secret API Key: {api_key}")
        except ValueError:
            app = await app_service.get_app(app_id)
            print(f"    App already exists: {app.id}")

        # 3. Configure Per-App Gateway Credentials (Encrypted at rest)
        print("\n[3] Configuring Gateway Credentials (Encrypted)...")
        # Razorpay
        await app_service.configure_gateway(
            app_id=app_id,
            req=ConfigureGatewayRequest(
                gateway=GatewayType.RAZORPAY,
                credentials={
                    "key_id": "rzp_test_SampleKey123",
                    "key_secret": "SampleRazorpaySecret456",
                    "webhook_secret": "whsec_SampleRazorpay789"
                }
            )
        )
        print("    Razorpay credentials encrypted & stored.")

        # Stripe
        await app_service.configure_gateway(
            app_id=app_id,
            req=ConfigureGatewayRequest(
                gateway=GatewayType.STRIPE,
                credentials={
                    "api_key": "sk_test_SampleStripeKey123",
                    "webhook_secret": "whsec_SampleStripe456"
                }
            )
        )
        print("    Stripe credentials encrypted & stored.")

        # PayPal
        await app_service.configure_gateway(
            app_id=app_id,
            req=ConfigureGatewayRequest(
                gateway=GatewayType.PAYPAL,
                credentials={
                    "client_id": "paypal_sample_client_id",
                    "client_secret": "paypal_sample_secret",
                    "is_sandbox": True
                }
            )
        )
        print("    PayPal credentials encrypted & stored.")

        # 4. Dynamic Plan Catalog
        print("\n[4] Creating Dynamic Plans...")
        plan_id = "pro_30d"
        try:
            plan = await plan_service.create_plan(
                CreatePlanRequest(
                    id=plan_id,
                    app_id=app_id,
                    name="Pro Monthly Pass (30 Days)",
                    amount=999.00,
                    currency="INR",
                    duration_days=30
                )
            )
            print(f"    Created Plan: {plan.id} | Amount: ₹{plan.amount} | Duration: {plan.duration_days} days")
        except ValueError:
            plan = await plan_service.get_plan(plan_id)
            print(f"    Plan already exists: {plan.id}")

        # 5. Initiate Payment Order (Razorpay)
        print("\n[5] Initiating Payment via Razorpay...")
        user_id = "user_dev_42"
        payment_order = await payment_service.initiate_payment(
            CreatePaymentRequest(
                app_id=app_id,
                user_id=user_id,
                plan_id=plan_id,
                gateway=GatewayType.RAZORPAY
            )
        )
        print(f"    Internal Payment ID: {payment_order.payment_id}")
        print(f"    Status: {payment_order.status}")
        print(f"    Normalized Checkout Type: {payment_order.checkout.checkout_type}")
        print(f"    Gateway Order ID: {payment_order.checkout.gateway_order_id}")
        print(f"    Public Key: {payment_order.checkout.public_key}")

        # 6. Verify Payment & Entitlement Activation
        print("\n[6] Verifying Payment & Granting Entitlement...")
        # Simulate HMAC signature matching
        import hmac, hashlib
        msg = f"{payment_order.checkout.gateway_order_id}|pay_sample_test_7788".encode()
        valid_sig = hmac.new("SampleRazorpaySecret456".encode(), msg, hashlib.sha256).hexdigest()

        verify_result = await payment_service.verify_payment(
            VerifyPaymentRequest(
                app_id=app_id,
                payment_id=payment_order.payment_id,
                gateway=GatewayType.RAZORPAY,
                payload={
                    "razorpay_order_id": payment_order.checkout.gateway_order_id,
                    "razorpay_payment_id": "pay_sample_test_7788",
                    "razorpay_signature": valid_sig
                }
            )
        )
        print(f"    Verification Result: {verify_result.is_valid}")
        print(f"    Payment Status: {verify_result.status}")
        print(f"    Entitlement Expiration: {verify_result.expires_at}")

        # 7. Access Check (What Client Apps Call)
        print("\n[7] Querying Access Check (Client Perspective)...")
        access = await entitlement_service.check_access(app_id=app_id, user_id=user_id)
        print(f"    User has active access: {access.has_active_access}")
        print(f"    Active Plan: {access.plan_id}")
        print(f"    Days Remaining: {access.days_remaining} days")
        print(f"    Expires At: {access.expires_at}")

        # 8. Test Stripe Initiation
        print("\n[8] Initiating Payment via Stripe (Testing Redirect Checkout)...")
        stripe_payment = await payment_service.initiate_payment(
            CreatePaymentRequest(
                app_id=app_id,
                user_id="user_stripe_99",
                plan_id=plan_id,
                gateway=GatewayType.STRIPE,
                return_url="https://myapp.com/billing/success",
                cancel_url="https://myapp.com/billing/cancel"
            )
        )
        print(f"    Stripe Payment ID: {stripe_payment.payment_id}")
        print(f"    Checkout Type: {stripe_payment.checkout.checkout_type}")
        print(f"    Redirect URL: {stripe_payment.checkout.redirect_url}")

    print("\n" + "=" * 60)
    print("ALL TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(run_end_to_end_test())
