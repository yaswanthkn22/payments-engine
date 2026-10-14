from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.app_service import AppService
from app.services.plan_service import PlanService
from app.services.payment_service import PaymentService
from app.services.entitlement_service import EntitlementService

async def get_app_service(session: AsyncSession = Depends(get_db)) -> AppService:
    return AppService(session)

async def get_plan_service(session: AsyncSession = Depends(get_db)) -> PlanService:
    return PlanService(session)

async def get_payment_service(session: AsyncSession = Depends(get_db)) -> PaymentService:
    return PaymentService(session)

async def get_entitlement_service(session: AsyncSession = Depends(get_db)) -> EntitlementService:
    return EntitlementService(session)
