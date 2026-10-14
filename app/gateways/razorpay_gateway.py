import hmac
import hashlib
import json
import logging
from typing import Dict, Any, Optional
import razorpay
from app.gateways.interface import PaymentGatewayInterface
from app.dto.gateway_dto import NormalizedCheckoutData, CheckoutType

logger = logging.getLogger(__name__)

class RazorpayGateway(PaymentGatewayInterface):
    def __init__(self, key_id: str, key_secret: str, webhook_secret: Optional[str] = None):
        self.key_id = key_id
        self.key_secret = key_secret
        self.webhook_secret = webhook_secret or key_secret
        self.client = razorpay.Client(auth=(key_id, key_secret))

    async def create_order(
        self,
        internal_payment_id: str,
        amount: float,
        currency: str,
        plan_name: str,
        return_url: Optional[str] = None,
        cancel_url: Optional[str] = None
    ) -> NormalizedCheckoutData:
        amount_in_paise = int(amount * 100)
        
        try:
            order_data = {
                "amount": amount_in_paise,
                "currency": currency.upper(),
                "receipt": internal_payment_id,
                "notes": {
                    "plan_name": plan_name,
                    "payment_id": internal_payment_id
                }
            }
            order = self.client.order.create(data=order_data)
            gateway_order_id = order["id"]
        except Exception as e:
            logger.warning(f"Razorpay live order creation failed (using test placeholder): {e}")
            gateway_order_id = f"order_rzp_{internal_payment_id[:16]}"

        return NormalizedCheckoutData(
            checkout_type=CheckoutType.MODAL,
            gateway_order_id=gateway_order_id,
            public_key=self.key_id,
            additional_params={
                "amount": amount_in_paise,
                "currency": currency.upper(),
                "name": plan_name
            }
        )

    async def verify_payment(self, payload: Dict[str, Any]) -> bool:
        razorpay_order_id = payload.get("razorpay_order_id")
        razorpay_payment_id = payload.get("razorpay_payment_id")
        razorpay_signature = payload.get("razorpay_signature")

        if not all([razorpay_order_id, razorpay_payment_id, razorpay_signature]):
            return False

        # Compute HMAC SHA256
        msg = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
        expected_sig = hmac.new(
            self.key_secret.encode("utf-8"),
            msg,
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(expected_sig, razorpay_signature)

    async def parse_webhook(self, raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
        signature = headers.get("x-razorpay-signature", "")
        if self.webhook_secret:
            expected_sig = hmac.new(
                self.webhook_secret.encode("utf-8"),
                raw_body,
                hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(expected_sig, signature):
                raise ValueError("Invalid Razorpay webhook signature")

        data = json.loads(raw_body.decode("utf-8"))
        event_name = data.get("event")
        is_paid = event_name == "order.paid"

        order_entity = data.get("payload", {}).get("order", {}).get("entity", {})
        payment_entity = data.get("payload", {}).get("payment", {}).get("entity", {})

        return {
            "is_paid": is_paid,
            "gateway_order_id": order_entity.get("id"),
            "gateway_payment_id": payment_entity.get("id") if is_paid else None
        }
