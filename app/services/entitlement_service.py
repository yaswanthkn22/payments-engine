from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.user_entitlement import UserEntitlement
from app.dto.entitlement_dto import AccessCheckResponse
from app.repositories.entitlement_repo import EntitlementRepository

class EntitlementService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.entitlement_repo = EntitlementRepository(session)

    async def check_access(self, app_id: str, user_id: str) -> AccessCheckResponse:
        entitlement = await self.entitlement_repo.get_active_user_entitlement(app_id, user_id)
        if not entitlement:
            return AccessCheckResponse(
                has_active_access=False,
                app_id=app_id,
                user_id=user_id
            )

        now = datetime.utcnow()
        days_remaining = max(0, (entitlement.expires_at - now).days)

        return AccessCheckResponse(
            has_active_access=True,
            app_id=app_id,
            user_id=user_id,
            plan_id=entitlement.plan_id,
            starts_at=entitlement.starts_at,
            expires_at=entitlement.expires_at,
            days_remaining=days_remaining
        )

    async def get_user_entitlement(self, app_id: str, user_id: str) -> Optional[UserEntitlement]:
        return await self.entitlement_repo.get_user_entitlement(app_id, user_id)
