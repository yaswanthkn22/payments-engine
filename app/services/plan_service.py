from typing import Optional, Sequence
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.plan import Plan
from app.dto.plan_dto import CreatePlanRequest, UpdatePlanRequest
from app.repositories.plan_repo import PlanRepository
from app.repositories.app_repo import AppRepository

class PlanService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.plan_repo = PlanRepository(session)
        self.app_repo = AppRepository(session)

    async def create_plan(self, req: CreatePlanRequest) -> Plan:
        app = await self.app_repo.get_by_id(req.app_id)
        if not app:
            raise ValueError(f"App '{req.app_id}' does not exist.")

        existing_plan = await self.plan_repo.get_by_id(req.id)
        if existing_plan:
            raise ValueError(f"Plan '{req.id}' already exists.")

        plan = Plan(
            id=req.id,
            app_id=req.app_id,
            name=req.name,
            amount=req.amount,
            currency=req.currency.upper(),
            duration_days=req.duration_days,
            is_active=True,
            meta_data=req.metadata or {}
        )
        await self.plan_repo.create(plan)
        await self.session.commit()
        return plan

    async def get_plan(self, plan_id: str) -> Optional[Plan]:
        return await self.plan_repo.get_by_id(plan_id)

    async def get_plans_by_app(self, app_id: str, active_only: bool = True) -> Sequence[Plan]:
        return await self.plan_repo.get_plans_by_app(app_id, active_only=active_only)

    async def update_plan(self, plan_id: str, req: UpdatePlanRequest) -> Optional[Plan]:
        plan = await self.plan_repo.get_by_id(plan_id)
        if not plan:
            return None

        if req.name is not None:
            plan.name = req.name
        if req.amount is not None:
            plan.amount = req.amount
        if req.currency is not None:
            plan.currency = req.currency.upper()
        if req.duration_days is not None:
            plan.duration_days = req.duration_days
        if req.is_active is not None:
            plan.is_active = req.is_active
        if req.metadata is not None:
            plan.meta_data = req.metadata

        await self.plan_repo.update(plan)
        await self.session.commit()
        return plan

    async def get_paginated_plans(
        self,
        page: int = 1,
        page_size: int = 20,
        app_id: Optional[str] = None,
        active_only: Optional[bool] = None,
        search: Optional[str] = None
    ) -> tuple[Sequence[Plan], int]:
        filters = []
        if app_id:
            filters.append(Plan.app_id == app_id)
        if active_only is not None:
            filters.append(Plan.is_active == active_only)
        if search:
            filters.append(Plan.name.ilike(f"%{search}%") | Plan.id.ilike(f"%{search}%"))

        skip = (page - 1) * page_size
        total = await self.plan_repo.count(where_clauses=filters)
        items = await self.plan_repo.get_paginated(skip=skip, limit=page_size, order_by=Plan.created_at.desc(), where_clauses=filters)
        return items, total

