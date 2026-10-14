from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from app.dto.app_dto import (
    CreateAppRequest,
    AppResponse,
    ConfigureGatewayRequest,
    AppGatewayConfigResponse
)
from app.services.app_service import AppService
from app.core.dependencies import get_app_service

router = APIRouter(prefix="/api/v1/apps", tags=["Apps & Gateway Configurations"])

@router.post("", response_model=AppResponse, status_code=status.HTTP_201_CREATED)
async def create_app(
    request: CreateAppRequest,
    service: AppService = Depends(get_app_service)
):
    try:
        app = await service.create_app(request)
        return AppResponse.model_validate(app)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("", response_model=List[AppResponse])
async def list_apps(
    service: AppService = Depends(get_app_service)
):
    apps = await service.get_all_apps()
    return [AppResponse.model_validate(a) for a in apps]

@router.get("/{app_id}", response_model=AppResponse)
async def get_app(
    app_id: str,
    service: AppService = Depends(get_app_service)
):
    app = await service.get_app(app_id)
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"App '{app_id}' not found.")
    return AppResponse.model_validate(app)

@router.post("/{app_id}/gateways", response_model=AppGatewayConfigResponse, status_code=status.HTTP_200_OK)
async def configure_gateway(
    app_id: str,
    request: ConfigureGatewayRequest,
    service: AppService = Depends(get_app_service)
):
    try:
        config = await service.configure_gateway(app_id, request)
        return AppGatewayConfigResponse.model_validate(config)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/{app_id}/gateways", response_model=List[AppGatewayConfigResponse])
async def get_gateway_configs(
    app_id: str,
    service: AppService = Depends(get_app_service)
):
    configs = await service.get_gateway_configs(app_id)
    return [AppGatewayConfigResponse.model_validate(c) for c in configs]
