from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.admin import Admin
from app.repositories.base_repo import BaseRepository

class AdminRepository(BaseRepository[Admin]):
    def __init__(self, session: AsyncSession):
        super().__init__(Admin, session)

    async def get_by_email(self, email: str) -> Optional[Admin]:
        stmt = select(Admin).where(Admin.email == email.strip().lower())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
