from typing import List, Optional, Union
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.dto.entitlement_dto import AccessCheckResponse, UserEntitlementResponse, UpdateEntitlementRequest
from app.dto.pagination_dto import PaginatedResponse, PaginationMeta
from app.services.entitlement_service import EntitlementService
from app.core.dependencies import get_entitlement_service, get_current_caller, verify_app_access, Caller

router = APIRouter(prefix="/api/v1/entitlements", tags=["User Entitlements & Access Validation"])

@router.get("/check", response_model=AccessCheckResponse)
async def check_user_access(
    app_id: str = Query(..., description="App slug"),
    user_id: str = Query(..., description="Client user ID"),
    caller: Caller = Depends(get_current_caller),
    service: EntitlementService = Depends(get_entitlement_service)
):
    """Client applications call this to verify if user has active plan and check days remaining."""
    verify_app_access(caller, app_id)
    return await service.check_access(app_id=app_id, user_id=user_id)

@router.get("/user", response_model=UserEntitlementResponse)
async def get_user_entitlement(
    app_id: str = Query(..., description="App slug"),
    user_id: str = Query(..., description="Client user ID"),
    caller: Caller = Depends(get_current_caller),
    service: EntitlementService = Depends(get_entitlement_service)
):
    verify_app_access(caller, app_id)
    entitlement = await service.get_user_entitlement(app_id=app_id, user_id=user_id)
    if not entitlement:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No entitlement record found for user.")
    return UserEntitlementResponse.model_validate(entitlement)

@router.get("", response_model=Union[PaginatedResponse[UserEntitlementResponse], List[UserEntitlementResponse]])
async def list_entitlements(
    app_id: Optional[str] = Query(None, description="App slug to filter by"),
    user_id: Optional[str] = Query(None, description="User ID to filter by"),
    status: Optional[str] = Query(None, description="ACTIVE, EXPIRED, or REVOKED"),
    search: Optional[str] = Query(None, description="Search term for user ID or plan ID"),
    page: Optional[int] = Query(None, ge=1, description="Page number for pagination"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    caller: Caller = Depends(get_current_caller),
    service: EntitlementService = Depends(get_entitlement_service)
):
    """Lists user entitlements with filtering and pagination."""
    if caller.is_app:
        app_id = caller.app.id

    items, total = await service.get_paginated_entitlements(
        page=page or 1,
        page_size=page_size,
        app_id=app_id,
        user_id=user_id,
        status=status,
        search=search
    )
    resp_items = [UserEntitlementResponse.model_validate(e) for e in items]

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

@router.put("/{entitlement_id}", response_model=UserEntitlementResponse)
async def update_entitlement(
    entitlement_id: int,
    request: UpdateEntitlementRequest,
    caller: Caller = Depends(get_current_caller),
    service: EntitlementService = Depends(get_entitlement_service)
):
    """Updates an entitlement (e.g. revoke, activate, or extend expiration date)."""
    try:
        updated = await service.update_entitlement(entitlement_id, request)
        verify_app_access(caller, updated.app_id)
        return UserEntitlementResponse.model_validate(updated)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
