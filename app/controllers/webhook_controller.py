from fastapi import APIRouter, Request, Depends, HTTPException, status
from app.services.payment_service import PaymentService
from app.core.dependencies import get_payment_service

router = APIRouter(prefix="/api/v1/webhooks", tags=["Multi-Tenant Gateway Webhooks"])

@router.post("/{gateway}/{app_id}", status_code=status.HTTP_200_OK)
async def handle_gateway_webhook(
    gateway: str,
    app_id: str,
    request: Request,
    service: PaymentService = Depends(get_payment_service)
):
    """
    Ingests raw byte body to preserve exact HMAC hash signature for Razorpay, Stripe, or PayPal.
    Routes to the correct app tenant config using URL path parameters.
    """
    raw_body: bytes = await request.body()
    headers = dict(request.headers)

    try:
        result = await service.process_webhook(
            gateway_type=gateway.upper(),
            app_id=app_id,
            raw_body=raw_body,
            headers=headers
        )
        return {"status": "success", "processed": True, "details": result}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Webhook processing error: {str(e)}")
