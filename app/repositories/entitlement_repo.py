from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.domain.user_entitlement import UserEntitlement
from app.repositories.base_repo import BaseRepository

class EntitlementRepository(BaseRepository[UserEntitlement]):
    def __init__(self, session: AsyncSession):
        super().__init__(UserEntitlement, session)

    async def get_user_entitlement(self, app_id: str, user_id: str) -> Optional[UserEntitlement]:
        stmt = select(UserEntitlement).where(
            UserEntitlement.app_id == app_id,
            UserEntitlement.user_id == user_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_user_entitlement(self, app_id: str, user_id: str) -> Optional[UserEntitlement]:
        now = datetime.utcnow()
        stmt = select(UserEntitlement).where(
            UserEntitlement.app_id == app_id,
            UserEntitlement.user_id == user_id,
            UserEntitlement.status == "ACTIVE",
            UserEntitlement.expires_at > now
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
