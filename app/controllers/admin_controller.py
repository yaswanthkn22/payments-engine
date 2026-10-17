from collections import defaultdict
from typing import List, Optional, Union, Any
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from pydantic import ValidationError

from app.domain.admin import Admin
from app.dto.app_dto import (
    CreateAppRequest,
    CreateAppResponse,
    AppResponse,
    ConfigureGatewayRequest,
    CreateAppGatewayConfigDirectRequest,
    AppGatewayConfigResponse,
    RotateApiKeyResponse,
    UpdateAppRequest,
    UpdateAppGatewayConfigRequest
)
from app.dto.plan_dto import CreatePlanRequest, UpdatePlanRequest, PlanResponse
from app.dto.payment_dto import PaymentStatusResponse, UpdatePaymentRequest
from app.dto.entitlement_dto import UserEntitlementResponse, UpdateEntitlementRequest
from app.dto.pagination_dto import PaginatedResponse, PaginationMeta
from app.services.app_service import AppService
from app.services.plan_service import PlanService
from app.services.payment_service import PaymentService
from app.services.entitlement_service import EntitlementService
from app.core.dependencies import (
    get_current_admin,
    get_app_service,
    get_plan_service,
    get_payment_service,
    get_entitlement_service
)

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["Admin Management"],
    dependencies=[Depends(get_current_admin)]
)

# ==============================================================================
# Admin Tenant App Endpoints
# ==============================================================================

@router.post("/apps", response_model=CreateAppResponse, status_code=status.HTTP_201_CREATED)
async def admin_create_app(
    request: CreateAppRequest,
    service: AppService = Depends(get_app_service)
):
    """
    Onboards a new tenant app and generates a secure API key.
    Strictly restricted to authenticated admins.
    """
    try:
        app_entity, raw_api_key = await service.create_app(request)
        return CreateAppResponse(
            id=app_entity.id,
            name=app_entity.name,
            api_key=raw_api_key,
            api_key_prefix=app_entity.api_key_prefix,
            created_at=app_entity.created_at
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/apps", response_model=Union[PaginatedResponse[AppResponse], List[AppResponse]])
async def admin_list_apps(
    page: Optional[int] = Query(None, ge=1, description="Page number for pagination"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search term for app name or ID"),
    service: AppService = Depends(get_app_service)
):
    """Lists all tenant apps with optional pagination and search."""
    if page is not None:
        items, total = await service.get_paginated_apps(page=page, page_size=page_size, search=search)
        total_pages = (total + page_size - 1) // page_size if total > 0 else 1
        return PaginatedResponse(
            items=[AppResponse.model_validate(a) for a in items],
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_records=total,
                total_pages=total_pages,
                has_next=page < total_pages,
                has_prev=page > 1
            )
        )
    items = await service.get_all_apps()
    return [AppResponse.model_validate(a) for a in items]

@router.get("/apps/{app_id}", response_model=AppResponse)
async def admin_get_app(
    app_id: str,
    service: AppService = Depends(get_app_service)
):
    """Fetches details for any tenant app."""
    app_entity = await service.get_app(app_id)
    if not app_entity:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"App '{app_id}' not found.")
    return AppResponse.model_validate(app_entity)

@router.put("/apps/{app_id}", response_model=AppResponse)
async def admin_update_app(
    app_id: str,
    request: UpdateAppRequest,
    service: AppService = Depends(get_app_service)
):
    """Updates attributes of a tenant app (e.g. name)."""
    try:
        updated = await service.update_app(app_id, request)
        return AppResponse.model_validate(updated)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post("/apps/{app_id}/rotate-key", response_model=RotateApiKeyResponse)
async def admin_rotate_app_key(
    app_id: str,
    service: AppService = Depends(get_app_service)
):
    """
    Rotates the API key for an app tenant without requiring existing API key credentials.
    The new secret API key is returned ONLY once.
    """
    try:
        app_entity, new_key = await service.rotate_api_key(app_id)
        return RotateApiKeyResponse(
            id=app_entity.id,
            api_key=new_key,
            api_key_prefix=app_entity.api_key_prefix
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

# ==============================================================================
# Admin Gateway Config Endpoints
# ==============================================================================

@router.get("/gateway-configs", response_model=Union[PaginatedResponse[AppGatewayConfigResponse], List[AppGatewayConfigResponse]])
@router.get("/apps/configs/all", response_model=Union[PaginatedResponse[AppGatewayConfigResponse], List[AppGatewayConfigResponse]])
async def admin_list_gateway_configs(
    page: Optional[int] = Query(None, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    app_id: Optional[str] = Query(None),
    gateway: Optional[str] = Query(None),
    service: AppService = Depends(get_app_service)
):
    """Lists gateway configs with optional pagination and filtering."""
    items, total = await service.get_paginated_gateway_configs(
        page=page or 1,
        page_size=page_size,
        app_id=app_id,
        gateway=gateway
    )
    resp_items = [AppGatewayConfigResponse.model_validate(c) for c in items]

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

@router.post("/gateway-configs", response_model=List[AppGatewayConfigResponse], status_code=status.HTTP_200_OK)
@router.post("/apps/configs", response_model=List[AppGatewayConfigResponse], status_code=status.HTTP_200_OK)
async def admin_create_gateway_configs(
    request: Any = Body(..., description="Single gateway config or list of gateway configs"),
    service: AppService = Depends(get_app_service)
):
    """
    Creates or updates gateway configurations directly across apps.
    Supports single record or list of records executed in a single atomic transaction.
    """
    raw_list = request if isinstance(request, list) else [request]
    if not raw_list:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one gateway configuration must be provided.")

    validated_reqs: List[CreateAppGatewayConfigDirectRequest] = []
    try:
        for idx, item in enumerate(raw_list):
            if not isinstance(item, dict):
                raise ValueError(f"Gateway configuration at index {idx} must be a JSON object.")
            validated_reqs.append(CreateAppGatewayConfigDirectRequest.model_validate(item))
    except (ValidationError, ValueError) as e:
        err_msg = str(e)
        if isinstance(e, ValidationError):
            err_msgs = [err.get("msg", "").replace("Value error, ", "") for err in e.errors()]
            err_msg = "; ".join(err_msgs)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_msg)

    by_app = defaultdict(list)
    for r in validated_reqs:
        by_app[r.app_id].append(
            ConfigureGatewayRequest(
                gateway=r.gateway,
                credentials=r.credentials,
                is_active=r.is_active
            )
        )

    all_configs = []
    try:
        for target_app_id, gw_reqs in by_app.items():
            configs = await service.configure_gateways(target_app_id, gw_reqs)
            all_configs.extend(configs)
        return [AppGatewayConfigResponse.model_validate(c) for c in all_configs]
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.put("/gateway-configs/{config_id}", response_model=AppGatewayConfigResponse)
@router.put("/apps/configs/{config_id}", response_model=AppGatewayConfigResponse)
async def admin_update_gateway_config(
    config_id: int,
    request: UpdateAppGatewayConfigRequest,
    service: AppService = Depends(get_app_service)
):
    """Updates a gateway configuration (active status or credentials)."""
    try:
        updated = await service.update_gateway_config(config_id, request)
        return AppGatewayConfigResponse.model_validate(updated)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

# ==============================================================================
# Admin Dynamic Plan Endpoints
# ==============================================================================

@router.get("/plans", response_model=Union[PaginatedResponse[PlanResponse], List[PlanResponse]])
async def admin_list_plans(
    app_id: Optional[str] = Query(None, description="Filter by app slug"),
    active_only: Optional[bool] = Query(None, description="Filter for active plans only"),
    page: Optional[int] = Query(None, ge=1, description="Page number for pagination"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search plan name or ID"),
    service: PlanService = Depends(get_plan_service)
):
    """Lists plans across apps with pagination and filtering."""
    if page is not None:
        items, total = await service.get_paginated_plans(
            page=page,
            page_size=page_size,
            app_id=app_id,
            active_only=active_only,
            search=search
        )
        total_pages = (total + page_size - 1) // page_size if total > 0 else 1
        return PaginatedResponse(
            items=[PlanResponse.model_validate(p) for p in items],
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_records=total,
                total_pages=total_pages,
                has_next=page < total_pages,
                has_prev=page > 1
            )
        )
    plans, _ = await service.get_paginated_plans(page=1, page_size=1000, app_id=app_id, active_only=active_only)
    return [PlanResponse.model_validate(p) for p in plans]

@router.post("/plans", response_model=PlanResponse, status_code=status.HTTP_201_CREATED)
async def admin_create_plan(
    request: CreatePlanRequest,
    service: PlanService = Depends(get_plan_service)
):
    """Creates a pricing plan for any tenant app."""
    try:
        plan = await service.create_plan(request)
        return PlanResponse.model_validate(plan)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/plans/{plan_id}", response_model=PlanResponse)
async def admin_get_plan(
    plan_id: str,
    service: PlanService = Depends(get_plan_service)
):
    """Gets details for any plan."""
    plan = await service.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    return PlanResponse.model_validate(plan)

@router.put("/plans/{plan_id}", response_model=PlanResponse)
@router.patch("/plans/{plan_id}", response_model=PlanResponse)
async def admin_update_plan(
    plan_id: str,
    request: UpdatePlanRequest,
    service: PlanService = Depends(get_plan_service)
):
    """Updates pricing or metadata for any plan."""
    plan = await service.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    updated = await service.update_plan(plan_id, request)
    return PlanResponse.model_validate(updated)

# ==============================================================================
# Admin Payment Endpoints
# ==============================================================================

@router.get("/payments", response_model=Union[PaginatedResponse[PaymentStatusResponse], List[PaymentStatusResponse]])
async def admin_list_payments(
    app_id: Optional[str] = Query(None, description="App slug to filter by"),
    user_id: Optional[str] = Query(None, description="User ID to filter by"),
    gateway: Optional[str] = Query(None, description="RAZORPAY, STRIPE, or PAYPAL"),
    status_filter: Optional[str] = Query(None, alias="status", description="PENDING, SUCCESS, or FAILED"),
    search: Optional[str] = Query(None, description="Search term for payment ID or user ID"),
    page: Optional[int] = Query(None, ge=1, description="Page number for pagination"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    service: PaymentService = Depends(get_payment_service)
):
    """Lists payments across all apps with filtering and pagination."""
    items, total = await service.get_paginated_payments(
        page=page or 1,
        page_size=page_size,
        app_id=app_id,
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

@router.get("/payments/{payment_id}", response_model=PaymentStatusResponse)
async def admin_get_payment(
    payment_id: str,
    service: PaymentService = Depends(get_payment_service)
):
    """Gets details for any payment record."""
    payment = await service.get_payment(payment_id)
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Payment '{payment_id}' not found.")
    return PaymentStatusResponse.model_validate(payment)

@router.put("/payments/{payment_id}", response_model=PaymentStatusResponse)
async def admin_update_payment(
    payment_id: str,
    request: UpdatePaymentRequest,
    service: PaymentService = Depends(get_payment_service)
):
    """Updates a payment record (status reconciliation, metadata)."""
    payment = await service.get_payment(payment_id)
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Payment '{payment_id}' not found.")
    try:
        updated = await service.update_payment(payment_id, request)
        return PaymentStatusResponse.model_validate(updated)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

# ==============================================================================
# Admin User Entitlement Endpoints
# ==============================================================================

@router.get("/entitlements", response_model=Union[PaginatedResponse[UserEntitlementResponse], List[UserEntitlementResponse]])
async def admin_list_entitlements(
    app_id: Optional[str] = Query(None, description="App slug to filter by"),
    user_id: Optional[str] = Query(None, description="User ID to filter by"),
    status_filter: Optional[str] = Query(None, alias="status", description="ACTIVE, EXPIRED, or REVOKED"),
    search: Optional[str] = Query(None, description="Search term for user ID or plan ID"),
    page: Optional[int] = Query(None, ge=1, description="Page number for pagination"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    service: EntitlementService = Depends(get_entitlement_service)
):
    """Lists user entitlements across all apps with filtering and pagination."""
    items, total = await service.get_paginated_entitlements(
        page=page or 1,
        page_size=page_size,
        app_id=app_id,
        user_id=user_id,
        status=status_filter,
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

@router.get("/entitlements/{entitlement_id}", response_model=UserEntitlementResponse)
async def admin_get_entitlement(
    entitlement_id: int,
    service: EntitlementService = Depends(get_entitlement_service)
):
    """Gets details for an entitlement record."""
    entitlement = await service.get_entitlement_by_id(entitlement_id)
    if not entitlement:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Entitlement '{entitlement_id}' not found.")
    return UserEntitlementResponse.model_validate(entitlement)

@router.put("/entitlements/{entitlement_id}", response_model=UserEntitlementResponse)
async def admin_update_entitlement(
    entitlement_id: int,
    request: UpdateEntitlementRequest,
    service: EntitlementService = Depends(get_entitlement_service)
):
    """Updates an entitlement (status, expiration date)."""
    try:
        updated = await service.update_entitlement(entitlement_id, request)
        return UserEntitlementResponse.model_validate(updated)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
