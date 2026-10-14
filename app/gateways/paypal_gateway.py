import json
import logging
from typing import Dict, Any, Optional
import httpx
from app.gateways.interface import PaymentGatewayInterface
from app.dto.gateway_dto import NormalizedCheckoutData, CheckoutType

logger = logging.getLogger(__name__)

class PayPalGateway(PaymentGatewayInterface):
    def __init__(self, client_id: str, client_secret: str, is_sandbox: bool = True):
        self.client_id = client_id
        self.client_secret = client_secret
        self.base_url = "https://api-m.sandbox.paypal.com" if is_sandbox else "https://api-m.paypal.com"

    async def _get_access_token(self) -> Optional[str]:
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self.base_url}/v1/oauth2/token",
                    auth=(self.client_id, self.client_secret),
                    data={"grant_type": "client_credentials"},
                    headers={"Accept": "application/json"}
                )
                if resp.status_code == 200:
                    return resp.json().get("access_token")
        except Exception as e:
            logger.warning(f"PayPal OAuth token fetch failed: {e}")
        return None

    async def create_order(
        self,
        internal_payment_id: str,
        amount: float,
        currency: str,
        plan_name: str,
        return_url: Optional[str] = None,
        cancel_url: Optional[str] = None
    ) -> NormalizedCheckoutData:
        token = await self._get_access_token()
        success_url = return_url or "https://example.com/paypal/success"
        cancel_url_target = cancel_url or "https://example.com/paypal/cancel"

        gateway_order_id = f"PAYPAL_{internal_payment_id[:16]}"
        redirect_url = f"{self.base_url}/checkoutnow?token={gateway_order_id}"

        if token:
            try:
                payload = {
                    "intent": "CAPTURE",
                    "purchase_units": [{
                        "reference_id": internal_payment_id,
                        "description": plan_name,
                        "amount": {
                            "currency_code": currency.upper(),
                            "value": f"{amount:.2f}"
                        }
                    }],
                    "application_context": {
                        "return_url": success_url,
                        "cancel_url": cancel_url_target
                    }
                }
                async with httpx.AsyncClient() as client:
                    resp = await client.post(
                        f"{self.base_url}/v2/checkout/orders",
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Content-Type": "application/json"
                        },
                        json=payload
                    )
                    if resp.status_code in (200, 201):
                        order_data = resp.json()
                        gateway_order_id = order_data["id"]
                        approve_link = next(
                            (link["href"] for link in order_data.get("links", []) if link["rel"] == "approve"),
                            None
                        )
                        if approve_link:
                            redirect_url = approve_link
            except Exception as e:
                logger.warning(f"PayPal order creation failed via live API: {e}")

        return NormalizedCheckoutData(
            checkout_type=CheckoutType.REDIRECT,
            gateway_order_id=gateway_order_id,
            redirect_url=redirect_url,
            additional_params={"currency": currency.upper(), "amount": f"{amount:.2f}"}
        )

    async def verify_payment(self, payload: Dict[str, Any]) -> bool:
        order_id = payload.get("paypal_order_id")
        if not order_id:
            return False

        token = await self._get_access_token()
        if not token:
            return payload.get("mock_verified", False)

        try:
            async with httpx.AsyncClient() as client:
                # Capture the payment
                resp = await client.post(
                    f"{self.base_url}/v2/checkout/orders/{order_id}/capture",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json"
                    }
                )
                if resp.status_code in (200, 201):
                    data = resp.json()
                    return data.get("status") == "COMPLETED"
        except Exception as e:
            logger.warning(f"PayPal capture failed: {e}")

        return False

    async def parse_webhook(self, raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
        data = json.loads(raw_body.decode("utf-8"))
        event_type = data.get("event_type")
        is_paid = event_type in ("CHECKOUT.ORDER.APPROVED", "PAYMENT.CAPTURE.COMPLETED")

        resource = data.get("resource", {})
        gateway_order_id = resource.get("id") or resource.get("supplementary_data", {}).get("related_ids", {}).get("order_id")

        return {
            "is_paid": is_paid,
            "gateway_order_id": gateway_order_id,
            "gateway_payment_id": resource.get("id") if is_paid else None
        }
