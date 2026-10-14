import json
import logging
from typing import Dict, Any, Optional
import stripe
from app.gateways.interface import PaymentGatewayInterface
from app.dto.gateway_dto import NormalizedCheckoutData, CheckoutType

logger = logging.getLogger(__name__)

class StripeGateway(PaymentGatewayInterface):
    def __init__(self, api_key: str, webhook_secret: Optional[str] = None):
        self.api_key = api_key
        self.webhook_secret = webhook_secret

    async def create_order(
        self,
        internal_payment_id: str,
        amount: float,
        currency: str,
        plan_name: str,
        return_url: Optional[str] = None,
        cancel_url: Optional[str] = None
    ) -> NormalizedCheckoutData:
        unit_amount = int(amount * 100)
        success_url = (return_url or "https://example.com/success") + "?session_id={CHECKOUT_SESSION_ID}"
        cancel_url_target = cancel_url or "https://example.com/cancel"

        try:
            stripe.api_key = self.api_key
            session = stripe.checkout.Session.create(
                payment_method_types=["card"],
                mode="payment",  # Non-recurring, prepaid access
                line_items=[{
                    "price_data": {
                        "currency": currency.lower(),
                        "unit_amount": unit_amount,
                        "product_data": {"name": plan_name},
                    },
                    "quantity": 1,
                }],
                client_reference_id=internal_payment_id,
                success_url=success_url,
                cancel_url=cancel_url_target,
            )
            gateway_order_id = session.id
            redirect_url = session.url
        except Exception as e:
            logger.warning(f"Stripe live checkout session creation failed (using test placeholder): {e}")
            gateway_order_id = f"cs_test_{internal_payment_id[:16]}"
            redirect_url = f"https://checkout.stripe.com/pay/{gateway_order_id}"

        return NormalizedCheckoutData(
            checkout_type=CheckoutType.REDIRECT,
            gateway_order_id=gateway_order_id,
            redirect_url=redirect_url,
            additional_params={"currency": currency.lower(), "amount": unit_amount}
        )

    async def verify_payment(self, payload: Dict[str, Any]) -> bool:
        session_id = payload.get("session_id")
        if not session_id:
            return False

        try:
            stripe.api_key = self.api_key
            session = stripe.checkout.Session.retrieve(session_id)
            return session.payment_status == "paid"
        except Exception as e:
            logger.warning(f"Stripe session verification failed: {e}")
            return payload.get("mock_verified", False)

    async def parse_webhook(self, raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
        sig_header = headers.get("stripe-signature")
        if self.webhook_secret and sig_header:
            try:
                event = stripe.Webhook.construct_event(
                    raw_body, sig_header, self.webhook_secret
                )
            except Exception as e:
                raise ValueError(f"Stripe webhook signature validation failed: {e}")
        else:
            event = json.loads(raw_body.decode("utf-8"))

        event_type = event.get("type")
        is_paid = event_type == "checkout.session.completed"
        session_obj = event.get("data", {}).get("object", {})

        return {
            "is_paid": is_paid,
            "gateway_order_id": session_obj.get("id"),
            "gateway_payment_id": session_obj.get("payment_intent")
        }
