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

from pydantic import ValidationError

def validate_gateway_credentials(gateway: GatewayType, credentials: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validates gateway credential dictionary against its specific Pydantic schema.
    Returns clean, validated dictionary or raises a human-readable ValueError detailing
    missing and expected credential keys.
    """
    if not credentials or not isinstance(credentials, dict):
        raise ValueError("Credentials must be a non-empty JSON object.")

    schema = GATEWAY_CREDENTIAL_SCHEMAS.get(gateway)
    if not schema:
        supported = [g.value for g in GatewayType]
        raise ValueError(f"Unsupported gateway provider: '{gateway}'. Supported gateways: {supported}")

    try:
        validated = schema.model_validate(credentials)
        return validated.model_dump(exclude_none=True)
    except ValidationError:
        required_keys = [k for k, f in schema.model_fields.items() if f.is_required()]
        optional_keys = [k for k, f in schema.model_fields.items() if not f.is_required()]
        missing_keys = [k for k in required_keys if k not in credentials or credentials[k] in (None, "")]

        err_parts = [f"Invalid credentials for gateway '{gateway.value}'."]
        if missing_keys:
            err_parts.append(f"Missing required keys: {missing_keys}.")
        err_parts.append(f"Expected required keys: {required_keys}")
        if optional_keys:
            err_parts.append(f"(optional keys: {optional_keys}).")
        else:
            err_parts.append("(no optional keys).")

        raise ValueError(" ".join(err_parts))