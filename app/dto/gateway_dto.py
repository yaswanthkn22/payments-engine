from enum import Enum
from typing import Optional, Dict, Any, Type
from pydantic import BaseModel, Field
from app.domain.enums import GatewayType

class CheckoutType(str, Enum):
    MODAL = "MODAL"        # e.g., Razorpay Popup
    REDIRECT = "REDIRECT"  # e.g., Stripe Checkout / PayPal Web

class NormalizedCheckoutData(BaseModel):
    checkout_type: CheckoutType
    gateway_order_id: str
    redirect_url: Optional[str] = None
    public_key: Optional[str] = None
    additional_params: Optional[Dict[str, Any]] = None

# --- Gateway Credential Schemas ---

class RazorpayCredentials(BaseModel):
    key_id: str = Field(..., min_length=1, description="Razorpay Key ID (rzp_test_...)")
    key_secret: str = Field(..., min_length=1, description="Razorpay Key Secret")
    webhook_secret: Optional[str] = Field(None, description="Optional Razorpay webhook signature secret")

class StripeCredentials(BaseModel):
    api_key: str = Field(..., min_length=1, description="Stripe Secret API Key (sk_test_...)")
    webhook_secret: Optional[str] = Field(None, description="Optional Stripe webhook signing secret (whsec_...)")

class PayPalCredentials(BaseModel):
    client_id: str = Field(..., min_length=1, description="PayPal REST Client ID")
    client_secret: str = Field(..., min_length=1, description="PayPal REST Client Secret")
    is_sandbox: bool = Field(True, description="Enable PayPal sandbox mode")
    webhook_id: Optional[str] = Field(None, description="Optional PayPal Webhook ID")

GATEWAY_CREDENTIAL_SCHEMAS: Dict[GatewayType, Type[BaseModel]] = {
    GatewayType.RAZORPAY: RazorpayCredentials,
    GatewayType.STRIPE: StripeCredentials,
    GatewayType.PAYPAL: PayPalCredentials,
}

def validate_gateway_credentials(gateway: GatewayType, credentials: Dict[str, Any]) -> Dict[str, Any]:
    """Validates gateway credential dictionary against its specific Pydantic schema."""
    schema = GATEWAY_CREDENTIAL_SCHEMAS.get(gateway)
    if not schema:
        raise ValueError(f"Unsupported gateway provider: '{gateway}'")
    validated = schema.model_validate(credentials)
    return validated.model_dump(exclude_none=True)