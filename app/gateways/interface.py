from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from app.dto.gateway_dto import NormalizedCheckoutData

class PaymentGatewayInterface(ABC):
    """Abstract interface defining required contract for all payment gateways."""

    @abstractmethod
    async def create_order(
        self,
        internal_payment_id: str,
        amount: float,
        currency: str,
        plan_name: str,
        return_url: Optional[str] = None,
        cancel_url: Optional[str] = None
    ) -> NormalizedCheckoutData:
        """Calls gateway API to initiate an order/session and returns a normalized response."""
        pass

    @abstractmethod
    async def verify_payment(self, payload: Dict[str, Any]) -> bool:
        """Verifies synchronous payment return/signature from checkout frontend."""
        pass

    @abstractmethod
    async def parse_webhook(self, raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
        """
        Validates webhook authenticity and returns standardized status dict:
        {
            "is_paid": bool,
            "gateway_order_id": str,
            "gateway_payment_id": Optional[str]
        }
        """
        pass
