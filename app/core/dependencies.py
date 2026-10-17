from typing import AsyncGenerator, Any, Optional
from fastapi import Depends, Request, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPBearer, HTTPAuthorizationCredentials
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.core.security import decode_jwt_token
from app.domain.app import App
from app.domain.admin import Admin
from app.services.app_service import AppService
from app.services.plan_service import PlanService
from app.services.payment_service import PaymentService
from app.services.entitlement_service import EntitlementService
from app.services.admin_service import AdminService

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
bearer_scheme = HTTPBearer(auto_error=False)

async def get_session(request: Request) -> AsyncGenerator[Any, None]:
    """
    Resolves the database session:
    - If running inside Cloudflare Python Workers (request.scope['env'].DB present):
      Yields a native D1Session adapter communicating via in-process Edge IPC.
      The local SQLAlchemy engine is NEVER initialized or touched.
    - Otherwise (local development, test scripts, or future Docker/VPS hosting):
      Lazily opens and yields standard SQLAlchemy AsyncSession, closing it upon request completion.
    """
    env = request.scope.get("env")
    if env and hasattr(env, "DB"):
        from app.core.d1_session import D1Session
        yield D1Session(env.DB)
        return

    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

async def get_app_service(session = Depends(get_session)) -> AppService:
    return AppService(session)

async def get_plan_service(session = Depends(get_session)) -> PlanService:
    return PlanService(session)

async def get_payment_service(session = Depends(get_session)) -> PaymentService:
    return PaymentService(session)

async def get_entitlement_service(session = Depends(get_session)) -> EntitlementService:
    return EntitlementService(session)

async def get_admin_service(session = Depends(get_session)) -> AdminService:
    return AdminService(session)

async def get_current_admin(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(bearer_scheme),
    admin_service: AdminService = Depends(get_admin_service)
) -> Admin:
    """
    FastAPI dependency that extracts and validates the Admin Bearer JWT.
    Ensures the admin's email is still present in the whitelist.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication failed: Missing 'Authorization: Bearer <token>' header."
        )

    try:
        payload = decode_jwt_token(credentials.credentials)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Admin authentication failed: {str(e)}"
        )

    admin_id = payload.get("sub")
    if not admin_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication failed: Invalid token payload."
        )

    admin = await admin_service.get_admin_by_id(admin_id)
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication failed: Admin user no longer exists."
        )

    if admin.email.lower() not in settings.admin_emails_set:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Admin email is no longer authorized in settings."
        )

    return admin

async def get_current_app(
    api_key: Optional[str] = Security(api_key_header),
    app_service: AppService = Depends(get_app_service)
) -> App:
    """
    FastAPI dependency that extracts and authenticates the X-API-Key header.
    Returns the authenticated App entity, or raises HTTP 401 Unauthorized.
    """
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed: Missing 'X-API-Key' header."
        )

    app = await app_service.get_app_by_api_key(api_key)
    if not app:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed: Invalid 'X-API-Key' provided."
        )

    return app

