from typing import Optional, Sequence
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.app import App
from app.domain.app_gateway_config import AppGatewayConfig
from app.dto.app_dto import CreateAppRequest, ConfigureGatewayRequest
from app.repositories.app_repo import AppRepository
from app.repositories.app_config_repo import AppConfigRepository
from app.core.security import encrypt_credentials

class AppService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.app_repo = AppRepository(session)
        self.config_repo = AppConfigRepository(session)

    async def create_app(self, req: CreateAppRequest) -> App:
        existing = await self.app_repo.get_by_id(req.id)
        if existing:
            raise ValueError(f"App with ID '{req.id}' already exists.")

        app_entity = App(id=req.id, name=req.name)
        await self.app_repo.create(app_entity)
        await self.session.commit()
        return app_entity

    async def get_app(self, app_id: str) -> Optional[App]:
        return await self.app_repo.get_by_id(app_id)

    async def get_all_apps(self) -> Sequence[App]:
        return await self.app_repo.get_all()

    async def configure_gateway(self, app_id: str, req: ConfigureGatewayRequest) -> AppGatewayConfig:
        app = await self.app_repo.get_by_id(app_id)
        if not app:
            raise ValueError(f"App '{app_id}' does not exist.")

        encrypted_creds = encrypt_credentials(req.credentials)
        existing_config = await self.config_repo.get_by_app_and_gateway(app_id, req.gateway.value)

        if existing_config:
            existing_config.encrypted_credentials = encrypted_creds
            existing_config.is_active = req.is_active
            await self.config_repo.update(existing_config)
            config_entity = existing_config
        else:
            config_entity = AppGatewayConfig(
                app_id=app_id,
                gateway=req.gateway.value,
                encrypted_credentials=encrypted_creds,
                is_active=req.is_active
            )
            await self.config_repo.create(config_entity)

        await self.session.commit()
        return config_entity

    async def get_gateway_configs(self, app_id: str) -> Sequence[AppGatewayConfig]:
        return await self.config_repo.get_configs_by_app(app_id)
