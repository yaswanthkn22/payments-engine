from enum import Enum

class GatewayType(str, Enum):
    RAZORPAY = "RAZORPAY"
    STRIPE = "STRIPE"
    PAYPAL = "PAYPAL"

class PaymentStatus(str, Enum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"

class EntitlementStatus(str, Enum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
