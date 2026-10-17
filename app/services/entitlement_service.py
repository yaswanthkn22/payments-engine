from datetime import datetime
from typing import Optional, Sequence
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.user_entitlement import UserEntitlement
from app.dto.entitlement_dto import AccessCheckResponse, UpdateEntitlementRequest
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

    async def get_entitlement_by_id(self, entitlement_id: int) -> Optional[UserEntitlement]:
        return await self.entitlement_repo.get_by_id(entitlement_id)

    async def get_paginated_entitlements(
        self,
        page: int = 1,
        page_size: int = 20,
        app_id: Optional[str] = None,
        user_id: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None
    ) -> tuple[Sequence[UserEntitlement], int]:
        filters = []
        if app_id:
            filters.append(UserEntitlement.app_id == app_id)
        if user_id:
            filters.append(UserEntitlement.user_id == user_id)
        if status:
            filters.append(UserEntitlement.status == status)
        if search:
            filters.append(UserEntitlement.user_id.ilike(f"%{search}%") | UserEntitlement.plan_id.ilike(f"%{search}%"))

        skip = (page - 1) * page_size
        total = await self.entitlement_repo.count(where_clauses=filters)
        items = await self.entitlement_repo.get_paginated(skip=skip, limit=page_size, order_by=UserEntitlement.id.desc(), where_clauses=filters)
        return items, total

    async def update_entitlement(self, entitlement_id: int, req: UpdateEntitlementRequest) -> UserEntitlement:
        entitlement = await self.entitlement_repo.get_by_id(entitlement_id)
        if not entitlement:
            raise ValueError(f"User entitlement '{entitlement_id}' not found.")
        if req.status is not None:
            entitlement.status = req.status.upper()
        if req.expires_at is not None:
            entitlement.expires_at = req.expires_at
        await self.entitlement_repo.update(entitlement)
        await self.session.commit()
        return entitlement

