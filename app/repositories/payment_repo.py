from typing import Optional, Sequence
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.domain.payment import Payment
from app.repositories.base_repo import BaseRepository

class PaymentRepository(BaseRepository[Payment]):
    def __init__(self, session: AsyncSession):
        super().__init__(Payment, session)

    async def get_by_gateway_order_id(self, gateway_order_id: str) -> Optional[Payment]:
        stmt = select(Payment).where(Payment.gateway_order_id == gateway_order_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_payments(self, app_id: str, user_id: str) -> Sequence[Payment]:
        stmt = select(Payment).where(
            Payment.app_id == app_id,
            Payment.user_id == user_id
        ).order_by(Payment.created_at.desc())
        result = await self.session.execute(stmt)
        return result.scalars().all()
