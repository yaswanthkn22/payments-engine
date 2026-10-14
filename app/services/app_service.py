from typing import Optional, Sequence, List
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.app import App
from app.domain.app_gateway_config import AppGatewayConfig
from app.dto.app_dto import (
    CreateAppRequest,
    ConfigureGatewayRequest,
    UpdateAppRequest,
    UpdateAppGatewayConfigRequest
)
from app.repositories.app_repo import AppRepository
from app.repositories.app_config_repo import AppConfigRepository
from app.core.security import generate_api_key, hash_api_key

class AppService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.app_repo = AppRepository(session)
        self.config_repo = AppConfigRepository(session)

    async def create_app(self, req: CreateAppRequest) -> tuple[App, str]:
        existing = await self.app_repo.get_by_id(req.id)
        if existing:
            raise ValueError(f"App with ID '{req.id}' already exists.")

        raw_api_key, key_prefix, key_hash = generate_api_key(prefix=f"pe_{req.id[:8]}")
        app_entity = App(
            id=req.id,
            name=req.name,
            api_key_hash=key_hash,
            api_key_prefix=key_prefix
        )
        await self.app_repo.create(app_entity)
        await self.session.commit()
        return app_entity, raw_api_key

    async def get_app_by_api_key(self, api_key: str) -> Optional[App]:
        key_hash = hash_api_key(api_key)
        return await self.app_repo.get_by_api_key_hash(key_hash)

    async def rotate_api_key(self, app_id: str) -> tuple[App, str]:
        app = await self.app_repo.get_by_id(app_id)
        if not app:
            raise ValueError(f"App '{app_id}' does not exist.")

        raw_api_key, key_prefix, key_hash = generate_api_key(prefix=f"pe_{app.id[:8]}")
        app.api_key_hash = key_hash
        app.api_key_prefix = key_prefix
        await self.app_repo.update(app)
        await self.session.commit()
        return app, raw_api_key

    async def get_app(self, app_id: str) -> Optional[App]:
        return await self.app_repo.get_by_id(app_id)

    async def get_all_apps(self) -> Sequence[App]:
        return await self.app_repo.get_all()

    async def configure_gateways(
        self,
        app_id: str,
        gateway_requests: Sequence[ConfigureGatewayRequest]
    ) -> Sequence[AppGatewayConfig]:
        """
        Configures multiple payment gateways for an app tenant in a single atomic database transaction.
        Validates the list, checks for duplicate gateways, and creates/updates records atomically.
        """
        if not gateway_requests:
            raise ValueError("At least one gateway configuration must be provided.")

        app = await self.app_repo.get_by_id(app_id)
        if not app:
            raise ValueError(f"App '{app_id}' does not exist.")

        # Validate no duplicate gateway types within the request payload
        seen_gateways = set()
        for req in gateway_requests:
            gw_val = req.gateway.value if hasattr(req.gateway, "value") else str(req.gateway)
            if gw_val in seen_gateways:
                raise ValueError(
                    f"Duplicate gateway '{gw_val}' detected in request. Each gateway type can only be configured once per request."
                )
            seen_gateways.add(gw_val)
            if not req.credentials:
                raise ValueError(f"Credentials for gateway '{gw_val}' cannot be empty.")

        config_entities: List[AppGatewayConfig] = []
        for req in gateway_requests:
            gw_val = req.gateway.value if hasattr(req.gateway, "value") else str(req.gateway)
            existing_config = await self.config_repo.get_by_app_and_gateway(app_id, gw_val, active_only=False)

            if existing_config:
                existing_config.credentials = req.credentials
                existing_config.is_active = req.is_active
                await self.config_repo.update(existing_config)
                config_entities.append(existing_config)
            else:
                config_entity = AppGatewayConfig(
                    app_id=app_id,
                    gateway=gw_val,
                    is_active=req.is_active
                )
                config_entity.credentials = req.credentials
                await self.config_repo.create(config_entity)
                config_entities.append(config_entity)

        # Single atomic transaction commit for the entire batch of records
        await self.session.commit()
        return config_entities

    async def configure_gateway(self, app_id: str, req: ConfigureGatewayRequest) -> AppGatewayConfig:
        """Convenience method configuring a single gateway by delegating to configure_gateways."""
        configs = await self.configure_gateways(app_id, [req])
        return configs[0]

    async def get_gateway_configs(self, app_id: str) -> Sequence[AppGatewayConfig]:
        return await self.config_repo.get_configs_by_app(app_id)

    async def get_paginated_apps(self, page: int = 1, page_size: int = 20, search: Optional[str] = None) -> tuple[Sequence[App], int]:
        filters = []
        if search:
            filters.append(App.name.ilike(f"%{search}%") | App.id.ilike(f"%{search}%"))
        skip = (page - 1) * page_size
        total = await self.app_repo.count(where_clauses=filters)
        items = await self.app_repo.get_paginated(skip=skip, limit=page_size, order_by=App.created_at.desc(), where_clauses=filters)
        return items, total

    async def update_app(self, app_id: str, req: "UpdateAppRequest") -> App:
        app = await self.app_repo.get_by_id(app_id)
        if not app:
            raise ValueError(f"App '{app_id}' does not exist.")
        if req.name is not None:
            app.name = req.name
        await self.app_repo.update(app)
        await self.session.commit()
        return app

    async def get_paginated_gateway_configs(
        self,
        page: int = 1,
        page_size: int = 20,
        app_id: Optional[str] = None,
        gateway: Optional[str] = None
    ) -> tuple[Sequence[AppGatewayConfig], int]:
        filters = []
        if app_id:
            filters.append(AppGatewayConfig.app_id == app_id)
        if gateway:
            filters.append(AppGatewayConfig.gateway == gateway)
        skip = (page - 1) * page_size
        total = await self.config_repo.count(where_clauses=filters)
        items = await self.config_repo.get_paginated(skip=skip, limit=page_size, order_by=AppGatewayConfig.id.desc(), where_clauses=filters)
        return items, total

    async def update_gateway_config(self, config_id: int, req: "UpdateAppGatewayConfigRequest") -> AppGatewayConfig:
        config = await self.config_repo.get_by_id(config_id)
        if not config:
            raise ValueError(f"Gateway config with ID {config_id} not found.")
        if req.is_active is not None:
            config.is_active = req.is_active
        if req.credentials is not None:
            config.credentials = req.credentials
        await self.config_repo.update(config)
        await self.session.commit()
        return config

