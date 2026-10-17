from typing import List, Optional, Union
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.domain.app import App
from app.dto.payment_dto import (
    CreatePaymentRequest,
    CreatePaymentResponse,
    VerifyPaymentRequest,
    VerifyPaymentResponse,
    PaymentStatusResponse
)
from app.dto.pagination_dto import PaginatedResponse, PaginationMeta
from app.services.payment_service import PaymentService
from app.core.dependencies import get_payment_service, get_current_app

router = APIRouter(prefix="/api/v1/payments", tags=["Client Payments & Orders"])

@router.post("/create", response_model=CreatePaymentResponse, status_code=status.HTTP_201_CREATED)
async def create_payment_order(
    request: CreatePaymentRequest,
    current_app: App = Depends(get_current_app),
    service: PaymentService = Depends(get_payment_service)
):
    """Initiates a payment order for the authenticated tenant app."""
    if request.app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot initiate payments for '{request.app_id}'."
        )

    try:
        return await service.initiate_payment(request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post("/verify", response_model=VerifyPaymentResponse)
async def verify_payment(
    request: VerifyPaymentRequest,
    current_app: App = Depends(get_current_app),
    service: PaymentService = Depends(get_payment_service)
):
    """Verifies a completed payment for the authenticated tenant app."""
    if request.app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot verify payments for '{request.app_id}'."
        )

    try:
        return await service.verify_payment(request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("", response_model=Union[PaginatedResponse[PaymentStatusResponse], List[PaymentStatusResponse]])
async def list_payments(
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    gateway: Optional[str] = Query(None, description="RAZORPAY, STRIPE, or PAYPAL"),
    status_filter: Optional[str] = Query(None, alias="status", description="PENDING, SUCCESS, or FAILED"),
    search: Optional[str] = Query(None, description="Search term for payment ID or user ID"),
    page: Optional[int] = Query(None, ge=1, description="Page number for pagination"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    current_app: App = Depends(get_current_app),
    service: PaymentService = Depends(get_payment_service)
):
    """Lists payments belonging to the authenticated tenant app."""
    items, total = await service.get_paginated_payments(
        page=page or 1,
        page_size=page_size,
        app_id=current_app.id,
        user_id=user_id,
        gateway=gateway,
        status=status_filter,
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
    current_app: App = Depends(get_current_app),
    service: PaymentService = Depends(get_payment_service)
):
    """Retrieves payment details for an order belonging to the authenticated tenant app."""
    payment = await service.get_payment(payment_id)
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Payment '{payment_id}' not found.")
    if payment.app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{payment.app_id}'."
        )
    return PaymentStatusResponse.model_validate(payment)

@router.get("/user/{user_id}", response_model=List[PaymentStatusResponse])
async def list_user_payments(
    user_id: str,
    app_id: Optional[str] = Query(None, description="Optional app slug"),
    current_app: App = Depends(get_current_app),
    service: PaymentService = Depends(get_payment_service)
):
    """Lists all payments for a specific user under the authenticated tenant app."""
    if app_id and app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{app_id}'."
        )
    payments = await service.get_user_payments(app_id=current_app.id, user_id=user_id)
    return [PaymentStatusResponse.model_validate(p) for p in payments]
