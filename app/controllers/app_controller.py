from typing import List, Optional, Union
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from app.domain.admin import Admin
from app.dto.app_dto import (
    CreateAppRequest,
    CreateAppResponse,
    AppResponse,
    ConfigureGatewayRequest,
    ConfigureGatewaysBatchRequest,
    CreateAppGatewayConfigDirectRequest,
    AppGatewayConfigResponse,
    RotateApiKeyResponse,
    UpdateAppRequest,
    UpdateAppGatewayConfigRequest
)
from app.dto.pagination_dto import PaginatedResponse, PaginationMeta
from app.services.app_service import AppService
from app.core.dependencies import (
    get_app_service,
    get_current_admin,
    get_current_caller,
    verify_app_access,
    Caller
)

router = APIRouter(prefix="/api/v1/apps", tags=["Apps & Gateway Configurations"])

@router.post("", response_model=CreateAppResponse, status_code=status.HTTP_201_CREATED)
async def create_app(
    request: CreateAppRequest,
    current_admin: Admin = Depends(get_current_admin),
    service: AppService = Depends(get_app_service)
):
    """
    Onboards a new tenant app and generates a secure API key.
    Restricted strictly to authenticated admins.
    The secret API key is returned ONLY once in this response.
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

@router.get("", response_model=Union[PaginatedResponse[AppResponse], List[AppResponse]])
async def list_apps(
    page: Optional[int] = Query(None, ge=1, description="Page number for pagination"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search term for app name or ID"),
    caller: Caller = Depends(get_current_caller),
    service: AppService = Depends(get_app_service)
):
    """
    Lists tenant apps:
    - Admins see all apps (with optional pagination and search).
    - Client apps see only their own app.
    """
    if caller.is_app:
        items = [caller.app]
        total = 1
    else:
        if page is not None:
            items, total = await service.get_paginated_apps(page=page, page_size=page_size, search=search)
        else:
            items = await service.get_all_apps()
            total = len(items)

    resp_items = [AppResponse.model_validate(a) for a in items]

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

@router.get("/{app_id}", response_model=AppResponse)
async def get_app(
    app_id: str,
    caller: Caller = Depends(get_current_caller),
    service: AppService = Depends(get_app_service)
):
    verify_app_access(caller, app_id)
    app = await service.get_app(app_id)
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"App '{app_id}' not found.")
    return AppResponse.model_validate(app)

@router.put("/{app_id}", response_model=AppResponse)
async def update_app(
    app_id: str,
    request: UpdateAppRequest,
    caller: Caller = Depends(get_current_caller),
    service: AppService = Depends(get_app_service)
):
    """Updates app attributes (e.g. name)."""
    verify_app_access(caller, app_id)
    try:
        updated = await service.update_app(app_id, request)
        return AppResponse.model_validate(updated)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post("/{app_id}/gateways", response_model=List[AppGatewayConfigResponse], status_code=status.HTTP_200_OK)
async def configure_gateways(
    app_id: str,
    request: Union[List[ConfigureGatewayRequest], ConfigureGatewaysBatchRequest, ConfigureGatewayRequest] = Body(...),
    caller: Caller = Depends(get_current_caller),
    service: AppService = Depends(get_app_service)
):
    """
    Configures payment gateways for an app tenant in a single atomic database transaction.
    Accepts a list of gateway configurations (or single object) and inserts/updates them atomically.
    """
    verify_app_access(caller, app_id)
    try:
        if isinstance(request, list):
            req_list = request
        elif isinstance(request, ConfigureGatewaysBatchRequest):
            req_list = request.gateways
        else:
            req_list = [request]

        configs = await service.configure_gateways(app_id, req_list)
        return [AppGatewayConfigResponse.model_validate(c) for c in configs]
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/{app_id}/gateways", response_model=List[AppGatewayConfigResponse])
async def get_gateway_configs(
    app_id: str,
    caller: Caller = Depends(get_current_caller),
    service: AppService = Depends(get_app_service)
):
    verify_app_access(caller, app_id)
    configs = await service.get_gateway_configs(app_id)
    return [AppGatewayConfigResponse.model_validate(c) for c in configs]

@router.post("/{app_id}/rotate-key", response_model=RotateApiKeyResponse)
async def rotate_api_key(
    app_id: str,
    caller: Caller = Depends(get_current_caller),
    service: AppService = Depends(get_app_service)
):
    """
    Rotates the API key for an app.
    Can be called by the client app (with existing key) or by an admin (without client key).
    The new secret API key is returned ONLY once.
    """
    verify_app_access(caller, app_id)
    try:
        app_entity, new_key = await service.rotate_api_key(app_id)
        return RotateApiKeyResponse(
            id=app_entity.id,
            api_key=new_key,
            api_key_prefix=app_entity.api_key_prefix
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post("/configs", response_model=List[AppGatewayConfigResponse], status_code=status.HTTP_200_OK)
async def create_gateway_config_direct(
    request: Union[List[CreateAppGatewayConfigDirectRequest], CreateAppGatewayConfigDirectRequest] = Body(...),
    caller: Caller = Depends(get_current_caller),
    service: AppService = Depends(get_app_service)
):
    """
    Creates or updates gateway configurations directly with app_id in payload.
    Supports single record or list of records in a single atomic transaction.
    """
    req_list = request if isinstance(request, list) else [request]
    if not req_list:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one gateway configuration must be provided.")

    from collections import defaultdict
    by_app = defaultdict(list)
    for r in req_list:
        verify_app_access(caller, r.app_id)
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

@router.get("/configs/all", response_model=Union[PaginatedResponse[AppGatewayConfigResponse], List[AppGatewayConfigResponse]])
async def list_all_gateway_configs(
    page: Optional[int] = Query(None, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    app_id: Optional[str] = Query(None),
    gateway: Optional[str] = Query(None),
    caller: Caller = Depends(get_current_caller),
    service: AppService = Depends(get_app_service)
):
    """Lists gateway configs with optional pagination and filtering."""
    if caller.is_app:
        app_id = caller.app.id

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

@router.put("/configs/{config_id}", response_model=AppGatewayConfigResponse)
async def update_gateway_config(
    config_id: int,
    request: UpdateAppGatewayConfigRequest,
    caller: Caller = Depends(get_current_caller),
    service: AppService = Depends(get_app_service)
):
    """Updates a gateway configuration (e.g. toggle active state or rotate credentials)."""
    try:
        updated = await service.update_gateway_config(config_id, request)
        verify_app_access(caller, updated.app_id)
        return AppGatewayConfigResponse.model_validate(updated)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
