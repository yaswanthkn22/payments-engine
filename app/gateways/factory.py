from typing import Dict, Any
from app.domain.enums import GatewayType
from app.gateways.interface import PaymentGatewayInterface
from app.gateways.razorpay_gateway import RazorpayGateway
from app.gateways.stripe_gateway import StripeGateway
from app.gateways.paypal_gateway import PayPalGateway

class PaymentGatewayFactory:
    """Factory to instantiate the appropriate payment gateway adapter with decrypted credentials."""

    @staticmethod
    def get_gateway(gateway_type: GatewayType | str, credentials: Dict[str, Any]) -> PaymentGatewayInterface:
        gt = GatewayType(gateway_type) if isinstance(gateway_type, str) else gateway_type

        if gt == GatewayType.RAZORPAY:
            return RazorpayGateway(
                key_id=credentials.get("key_id", "rzp_test_sample"),
                key_secret=credentials.get("key_secret", "secret_sample"),
                webhook_secret=credentials.get("webhook_secret")
            )
        elif gt == GatewayType.STRIPE:
            return StripeGateway(
                api_key=credentials.get("api_key", "sk_test_sample"),
                webhook_secret=credentials.get("webhook_secret")
            )
        elif gt == GatewayType.PAYPAL:
            return PayPalGateway(
                client_id=credentials.get("client_id", "paypal_sample_client_id"),
                client_secret=credentials.get("client_secret", "paypal_sample_secret"),
                is_sandbox=credentials.get("is_sandbox", True)
            )

        raise ValueError(f"Unsupported gateway provider: {gateway_type}")
