from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.app import App
from app.repositories.base_repo import BaseRepository

class AppRepository(BaseRepository[App]):
    def __init__(self, session: AsyncSession):
        super().__init__(App, session)

    async def get_by_api_key_hash(self, api_key_hash: str) -> Optional[App]:
        stmt = select(App).where(App.api_key_hash == api_key_hash)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
