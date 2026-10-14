from typing import List, Optional, Union
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.dto.payment_dto import (
    CreatePaymentRequest,
    CreatePaymentResponse,
    VerifyPaymentRequest,
    VerifyPaymentResponse,
    PaymentStatusResponse,
    UpdatePaymentRequest
)
from app.dto.pagination_dto import PaginatedResponse, PaginationMeta
from app.services.payment_service import PaymentService
from app.core.dependencies import get_payment_service, get_current_caller, verify_app_access, Caller

router = APIRouter(prefix="/api/v1/payments", tags=["Payments & Orders"])

@router.post("/create", response_model=CreatePaymentResponse, status_code=status.HTTP_201_CREATED)
async def create_payment_order(
    request: CreatePaymentRequest,
    caller: Caller = Depends(get_current_caller),
    service: PaymentService = Depends(get_payment_service)
):
    verify_app_access(caller, request.app_id)
    try:
        return await service.initiate_payment(request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post("/verify", response_model=VerifyPaymentResponse)
async def verify_payment(
    request: VerifyPaymentRequest,
    caller: Caller = Depends(get_current_caller),
    service: PaymentService = Depends(get_payment_service)
):
    verify_app_access(caller, request.app_id)
    try:
        return await service.verify_payment(request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("", response_model=Union[PaginatedResponse[PaymentStatusResponse], List[PaymentStatusResponse]])
async def list_payments(
    app_id: Optional[str] = Query(None, description="App slug to filter by"),
    user_id: Optional[str] = Query(None, description="User ID to filter by"),
    gateway: Optional[str] = Query(None, description="RAZORPAY, STRIPE, or PAYPAL"),
    status: Optional[str] = Query(None, description="PENDING, SUCCESS, or FAILED"),
    search: Optional[str] = Query(None, description="Search term for payment ID or user ID"),
    page: Optional[int] = Query(None, ge=1, description="Page number for pagination"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    caller: Caller = Depends(get_current_caller),
    service: PaymentService = Depends(get_payment_service)
):
    """Lists payments with filtering and optional pagination."""
    if caller.is_app:
        app_id = caller.app.id

    items, total = await service.get_paginated_payments(
        page=page or 1,
        page_size=page_size,
        app_id=app_id,
        user_id=user_id,
        gateway=gateway,
        status=status,
        search=search
    )
    resp_items = [PaymentStatusResponse.model_validate(p) for p in items]

    if page is not None:
        total_pages = (total + page_size - 1) // page_size if total > 0 else 1
        return PaginatedResponse(
            items=resp_items,
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_records=total,
                total_pages=total_pages,
                has_next=page < total_pages,
                has_prev=page > 1
            )
        )
    return resp_items

@router.get("/{payment_id}", response_model=PaymentStatusResponse)
async def get_payment(
    payment_id: str,
    caller: Caller = Depends(get_current_caller),
    service: PaymentService = Depends(get_payment_service)
):
    payment = await service.get_payment(payment_id)
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Payment '{payment_id}' not found.")
    verify_app_access(caller, payment.app_id)
    return PaymentStatusResponse.model_validate(payment)

@router.put("/{payment_id}", response_model=PaymentStatusResponse)
async def update_payment(
    payment_id: str,
    request: UpdatePaymentRequest,
    caller: Caller = Depends(get_current_caller),
    service: PaymentService = Depends(get_payment_service)
):
    """Updates a payment status (e.g. admin reconciliation)."""
    payment = await service.get_payment(payment_id)
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Payment '{payment_id}' not found.")
    verify_app_access(caller, payment.app_id)

    try:
        updated = await service.update_payment(payment_id, request)
        return PaymentStatusResponse.model_validate(updated)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/user/{user_id}", response_model=List[PaymentStatusResponse])
async def list_user_payments(
    user_id: str,
    app_id: str = Query(..., description="App slug"),
    caller: Caller = Depends(get_current_caller),
    service: PaymentService = Depends(get_payment_service)
):
    verify_app_access(caller, app_id)
    payments = await service.get_user_payments(app_id=app_id, user_id=user_id)
    return [PaymentStatusResponse.model_validate(p) for p in payments]
