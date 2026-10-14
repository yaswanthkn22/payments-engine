from typing import Sequence
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.domain.plan import Plan
from app.repositories.base_repo import BaseRepository

class PlanRepository(BaseRepository[Plan]):
    def __init__(self, session: AsyncSession):
        super().__init__(Plan, session)

    async def get_plans_by_app(self, app_id: str, active_only: bool = True) -> Sequence[Plan]:
        query = select(Plan).where(Plan.app_id == app_id)
        if active_only:
            query = query.where(Plan.is_active == True)
        result = await self.session.execute(query)
        return result.scalars().all()
