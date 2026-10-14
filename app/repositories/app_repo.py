from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.app import App
from app.repositories.base_repo import BaseRepository

class AppRepository(BaseRepository[App]):
    def __init__(self, session: AsyncSession):
        super().__init__(App, session)
