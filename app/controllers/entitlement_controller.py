from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.dto.entitlement_dto import AccessCheckResponse, UserEntitlementResponse
from app.services.entitlement_service import EntitlementService
from app.core.dependencies import get_entitlement_service

router = APIRouter(prefix="/api/v1/entitlements", tags=["User Entitlements & Access Validation"])

@router.get("/check", response_model=AccessCheckResponse)
async def check_user_access(
    app_id: str = Query(..., description="App slug"),
    user_id: str = Query(..., description="Client user ID"),
    service: EntitlementService = Depends(get_entitlement_service)
):
    """Client applications call this to verify if user has active plan and check days remaining."""
    return await service.check_access(app_id=app_id, user_id=user_id)

@router.get("/user", response_model=UserEntitlementResponse)
async def get_user_entitlement(
    app_id: str = Query(..., description="App slug"),
    user_id: str = Query(..., description="Client user ID"),
    service: EntitlementService = Depends(get_entitlement_service)
):
    entitlement = await service.get_user_entitlement(app_id=app_id, user_id=user_id)
    if not entitlement:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No entitlement record found for user.")
    return UserEntitlementResponse.model_validate(entitlement)
