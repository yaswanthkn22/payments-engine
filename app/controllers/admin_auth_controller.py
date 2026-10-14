from fastapi import APIRouter, Depends, HTTPException, status
from app.domain.admin import Admin
from app.dto.admin_dto import (
    CheckEmailRequest,
    CheckEmailResponse,
    SetupAdminRequest,
    AdminLoginRequest,
    AdminResponse,
    AdminTokenResponse
)
from app.services.admin_service import AdminService
from app.core.dependencies import get_admin_service, get_current_admin

router = APIRouter(prefix="/api/v1/admin/auth", tags=["Admin Authentication"])

@router.post("/check-email", response_model=CheckEmailResponse)
async def check_admin_email(
    request: CheckEmailRequest,
    service: AdminService = Depends(get_admin_service)
):
    """
    Checks if an email is in the admin whitelist and whether an account has been set up.
    """
    return await service.check_email(request)

@router.post("/setup", response_model=AdminTokenResponse, status_code=status.HTTP_201_CREATED)
async def setup_admin(
    request: SetupAdminRequest,
    service: AdminService = Depends(get_admin_service)
):
    """
    First-time admin setup for whitelisted email addresses. Sets password and returns JWT.
    """
    try:
        admin, token = await service.setup_admin(request)
        return AdminTokenResponse(
            access_token=token,
            token_type="bearer",
            admin=AdminResponse.model_validate(admin)
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post("/login", response_model=AdminTokenResponse)
async def admin_login(
    request: AdminLoginRequest,
    service: AdminService = Depends(get_admin_service)
):
    """
    Authenticates a registered admin and returns a 24-hour JWT Bearer token.
    """
    try:
        admin, token = await service.login(request)
        return AdminTokenResponse(
            access_token=token,
            token_type="bearer",
            admin=AdminResponse.model_validate(admin)
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

@router.get("/me", response_model=AdminResponse)
async def get_current_admin_profile(
    current_admin: Admin = Depends(get_current_admin)
):
    """
    Returns the currently logged-in admin's profile.
    """
    return AdminResponse.model_validate(current_admin)
