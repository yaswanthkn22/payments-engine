from typing import Generic, TypeVar, Type, Optional, Sequence, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.domain.base import Base

ModelType = TypeVar("ModelType", bound=Base)

class BaseRepository(Generic[ModelType]):
    """Generic repository providing standardized CRUD operations for any SQLAlchemy model."""

    def __init__(self, model: Type[ModelType], session: AsyncSession):
        self.model = model
        self.session = session

    async def get_by_id(self, id: Any) -> Optional[ModelType]:
        result = await self.session.execute(select(self.model).where(self.model.id == id))
        return result.scalar_one_or_none()

    async def count(
        self,
        *clauses,
        where_clauses: Optional[Sequence[Any]] = None
    ) -> int:
        all_clauses = list(clauses)
        if where_clauses:
            all_clauses.extend(where_clauses)
        stmt = select(func.count()).select_from(self.model)
        if all_clauses:
            stmt = stmt.where(*all_clauses)
        res = await self.session.execute(stmt)
        val = res.scalar()
        return int(val) if val is not None else 0

    async def get_paginated(
        self,
        skip: int = 0,
        limit: int = 20,
        order_by: Any = None,
        where_clauses: Optional[Sequence[Any]] = None
    ) -> Sequence[ModelType]:
        stmt = select(self.model)
        if where_clauses:
            stmt = stmt.where(*where_clauses)
        if order_by is not None:
            stmt = stmt.order_by(order_by)
        stmt = stmt.offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_all(self, skip: int = 0, limit: int = 100) -> Sequence[ModelType]:
        result = await self.session.execute(
            select(self.model).offset(skip).limit(limit)
        )
        return result.scalars().all()

    async def create(self, entity: ModelType) -> ModelType:
        self.session.add(entity)
        await self.session.flush()
        return entity

    async def update(self, entity: ModelType) -> ModelType:
        self.session.add(entity)
        await self.session.flush()
        return entity

    async def delete(self, id: Any) -> bool:
        entity = await self.get_by_id(id)
        if entity:
            await self.session.delete(entity)
            await self.session.flush()
            return True
        return False
