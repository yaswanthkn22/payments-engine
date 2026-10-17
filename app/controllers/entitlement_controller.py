from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.domain.app import App
from app.dto.entitlement_dto import AccessCheckResponse, UserEntitlementResponse
from app.services.entitlement_service import EntitlementService
from app.core.dependencies import get_entitlement_service, get_current_app

router = APIRouter(prefix="/api/v1/entitlements", tags=["Client User Entitlements"])

@router.get("/check", response_model=AccessCheckResponse)
async def check_user_access(
    user_id: str = Query(..., description="Client user ID"),
    app_id: Optional[str] = Query(None, description="Client app slug"),
    current_app: App = Depends(get_current_app),
    service: EntitlementService = Depends(get_entitlement_service)
):
    """Client applications call this to verify if a user has active prepaid access and check days remaining."""
    if app_id and app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{app_id}'."
        )

    return await service.check_access(app_id=current_app.id, user_id=user_id)

@router.get("/user", response_model=UserEntitlementResponse)
async def get_user_entitlement(
    user_id: str = Query(..., description="Client user ID"),
    app_id: Optional[str] = Query(None, description="Client app slug"),
    current_app: App = Depends(get_current_app),
    service: EntitlementService = Depends(get_entitlement_service)
):
    """Retrieves current entitlement record for a specific user under the authenticated tenant app."""
    if app_id and app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{app_id}'."
        )

    entitlement = await service.get_user_entitlement(app_id=current_app.id, user_id=user_id)
    if not entitlement:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No entitlement record found for user.")
    return UserEntitlementResponse.model_validate(entitlement)
