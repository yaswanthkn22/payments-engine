from enum import Enum
from typing import Optional, Dict, Any
from pydantic import BaseModel

class CheckoutType(str, Enum):
    MODAL = "MODAL"        # e.g., Razorpay Popup
    REDIRECT = "REDIRECT"  # e.g., Stripe Checkout / PayPal Web

class NormalizedCheckoutData(BaseModel):
    checkout_type: CheckoutType
    gateway_order_id: str
    redirect_url: Optional[str] = None
    public_key: Optional[str] = None
    additional_params: Optional[Dict[str, Any]] = None
