from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, AliasChoices
from app.domain.enums import GatewayType
from app.dto.gateway_dto import NormalizedCheckoutData

class CreatePaymentRequest(BaseModel):
    app_id: str = Field(..., description="App slug initiating payment")
    user_id: str = Field(..., description="Client user ID")
    plan_id: str = Field(..., description="Plan ID being purchased")
    gateway: GatewayType = Field(..., description="RAZORPAY, STRIPE, or PAYPAL")
    return_url: Optional[str] = Field(None, description="Frontend success return URL for redirects")
    cancel_url: Optional[str] = Field(None, description="Frontend cancel return URL for redirects")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Custom metadata dictionary")

class CreatePaymentResponse(BaseModel):
    payment_id: str
    app_id: str
    user_id: str
    plan_id: str
    amount: float
    currency: str
    gateway: GatewayType
    status: str
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, validation_alias=AliasChoices("meta_data", "metadata"), serialization_alias="metadata")
    checkout: NormalizedCheckoutData

    class Config:
        from_attributes = True
        populate_by_name = True

class VerifyPaymentRequest(BaseModel):
    app_id: str
    payment_id: str
    gateway: GatewayType
    payload: Dict[str, Any] = Field(..., description="Verification tokens from frontend (signatures/session_id)")

class VerifyPaymentResponse(BaseModel):
    payment_id: str
    status: str
    is_valid: bool
    plan_id: str
    expires_at: Optional[datetime] = None
    message: str

class PaymentStatusResponse(BaseModel):
    id: str
    app_id: str
    user_id: str
    plan_id: str
    gateway: str
    amount: float
    currency: str
    gateway_order_id: Optional[str] = None
    gateway_payment_id: Optional[str] = None
    status: str
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, validation_alias=AliasChoices("meta_data", "metadata"), serialization_alias="metadata")
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        populate_by_name = True

class UpdatePaymentRequest(BaseModel):
    status: Optional[str] = Field(None, description="PENDING, SUCCESS, or FAILED")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Custom metadata dictionary")

