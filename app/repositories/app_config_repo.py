from typing import Optional, Sequence
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.domain.app_gateway_config import AppGatewayConfig
from app.repositories.base_repo import BaseRepository

class AppConfigRepository(BaseRepository[AppGatewayConfig]):
    def __init__(self, session: AsyncSession):
        super().__init__(AppGatewayConfig, session)

    async def get_by_app_and_gateway(self, app_id: str, gateway: str, active_only: bool = True) -> Optional[AppGatewayConfig]:
        stmt = select(AppGatewayConfig).where(
            AppGatewayConfig.app_id == app_id,
            AppGatewayConfig.gateway == gateway
        )
        if active_only:
            stmt = stmt.where(AppGatewayConfig.is_active == True)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_configs_by_app(self, app_id: str) -> Sequence[AppGatewayConfig]:
        stmt = select(AppGatewayConfig).where(AppGatewayConfig.app_id == app_id)
        result = await self.session.execute(stmt)
        return result.scalars().all()
