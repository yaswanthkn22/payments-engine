from typing import List, Union, Any
from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import ValidationError

from app.domain.app import App
from app.dto.app_dto import (
    AppResponse,
    ConfigureGatewayRequest,
    ConfigureGatewaysBatchRequest,
    AppGatewayConfigResponse,
    RotateApiKeyResponse
)
from app.services.app_service import AppService
from app.core.dependencies import get_app_service, get_current_app

router = APIRouter(prefix="/api/v1/apps", tags=["Client App & Gateway Management"])

@router.get("/me", response_model=AppResponse)
async def get_my_app(
    current_app: App = Depends(get_current_app)
):
    """Returns details and configuration of the currently authenticated tenant app."""
    return AppResponse.model_validate(current_app)

@router.get("/{app_id}", response_model=AppResponse)
async def get_app(
    app_id: str,
    current_app: App = Depends(get_current_app),
    service: AppService = Depends(get_app_service)
):
    """Returns app details for the authenticated tenant."""
    if app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{app_id}'."
        )
    return AppResponse.model_validate(current_app)

@router.post("/{app_id}/gateways", response_model=List[AppGatewayConfigResponse], status_code=status.HTTP_200_OK)
async def configure_gateways(
    app_id: str,
    request: Any = Body(..., description="List of gateway configurations or single configuration"),
    current_app: App = Depends(get_current_app),
    service: AppService = Depends(get_app_service)
):
    """
    Configures payment gateways for the authenticated tenant app in a single atomic database transaction.
    Accepts a list of gateway configurations (or single object) and inserts/updates them atomically.
    """
    if app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{app_id}'."
        )

    if isinstance(request, ConfigureGatewaysBatchRequest):
        req_list = request.gateways
    elif isinstance(request, list):
        if not request:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one gateway configuration must be provided.")
        try:
            req_list = [
                item if isinstance(item, ConfigureGatewayRequest) else ConfigureGatewayRequest.model_validate(item)
                for item in request
            ]
        except (ValidationError, ValueError) as e:
            err_msg = str(e)
            if isinstance(e, ValidationError):
                err_msgs = [err.get("msg", "").replace("Value error, ", "") for err in e.errors()]
                err_msg = "; ".join(err_msgs)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_msg)
    else:
        try:
            req_list = [
                request if isinstance(request, ConfigureGatewayRequest) else ConfigureGatewayRequest.model_validate(request)
            ]
        except (ValidationError, ValueError) as e:
            err_msg = str(e)
            if isinstance(e, ValidationError):
                err_msgs = [err.get("msg", "").replace("Value error, ", "") for err in e.errors()]
                err_msg = "; ".join(err_msgs)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_msg)

    try:
        configs = await service.configure_gateways(app_id, req_list)
        return [AppGatewayConfigResponse.model_validate(c) for c in configs]
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/{app_id}/gateways", response_model=List[AppGatewayConfigResponse])
async def get_gateway_configs(
    app_id: str,
    current_app: App = Depends(get_current_app),
    service: AppService = Depends(get_app_service)
):
    """Retrieves configured gateways for the authenticated tenant app."""
    if app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{app_id}'."
        )
    configs = await service.get_gateway_configs(app_id)
    return [AppGatewayConfigResponse.model_validate(c) for c in configs]

@router.post("/{app_id}/rotate-key", response_model=RotateApiKeyResponse)
async def rotate_api_key(
    app_id: str,
    current_app: App = Depends(get_current_app),
    service: AppService = Depends(get_app_service)
):
    """
    Rotates the API key for the authenticated app.
    Requires current valid API key. The new secret API key is returned ONLY once.
    """
    if app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{app_id}'."
        )

    try:
        app_entity, new_key = await service.rotate_api_key(app_id)
        return RotateApiKeyResponse(
            id=app_entity.id,
            api_key=new_key,
            api_key_prefix=app_entity.api_key_prefix
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
