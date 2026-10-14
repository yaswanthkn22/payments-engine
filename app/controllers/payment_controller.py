from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.dto.payment_dto import (
    CreatePaymentRequest,
    CreatePaymentResponse,
    VerifyPaymentRequest,
    VerifyPaymentResponse,
    PaymentStatusResponse
)
from app.services.payment_service import PaymentService
from app.core.dependencies import get_payment_service

router = APIRouter(prefix="/api/v1/payments", tags=["Payments & Orders"])

@router.post("/create", response_model=CreatePaymentResponse, status_code=status.HTTP_201_CREATED)
async def create_payment_order(
    request: CreatePaymentRequest,
    service: PaymentService = Depends(get_payment_service)
):
    try:
        return await service.initiate_payment(request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post("/verify", response_model=VerifyPaymentResponse)
async def verify_payment(
    request: VerifyPaymentRequest,
    service: PaymentService = Depends(get_payment_service)
):
    try:
        return await service.verify_payment(request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/{payment_id}", response_model=PaymentStatusResponse)
async def get_payment(
    payment_id: str,
    service: PaymentService = Depends(get_payment_service)
):
    payment = await service.get_payment(payment_id)
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Payment '{payment_id}' not found.")
    return PaymentStatusResponse.model_validate(payment)

@router.get("/user/{user_id}", response_model=List[PaymentStatusResponse])
async def list_user_payments(
    user_id: str,
    app_id: str = Query(..., description="App slug"),
    service: PaymentService = Depends(get_payment_service)
):
    payments = await service.get_user_payments(app_id=app_id, user_id=user_id)
    return [PaymentStatusResponse.model_validate(p) for p in payments]
