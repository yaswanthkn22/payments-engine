from typing import AsyncGenerator, Optional
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession, AsyncEngine
from app.core.config import settings
from app.domain.base import Base

_engine: Optional[AsyncEngine] = None
_sessionmaker = None

def get_engine() -> AsyncEngine:
    """Lazily initializes and returns the async SQLAlchemy engine."""
    global _engine
    if _engine is None:
        _engine = create_async_engine(
            settings.DATABASE_URL,
            echo=False,
            connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
        )
    return _engine

def get_sessionmaker():
    """Lazily initializes and returns the sessionmaker."""
    global _sessionmaker
    if _sessionmaker is None:
        _sessionmaker = async_sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
            class_=AsyncSession
        )
    return _sessionmaker

class _LazySessionMaker:
    """Callable proxy so AsyncSessionLocal() continues to work as expected."""
    def __call__(self, *args, **kwargs):
        return get_sessionmaker()(*args, **kwargs)

AsyncSessionLocal = _LazySessionMaker()

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

async def init_db() -> None:
    if getattr(settings, "DATABASE_ENVIRONMENT", "").upper() == "D1":
        print("Skipped creating tables at the bootup, as the db environment is D1")
        return
    engine = get_engine()
    async with engine.begin() as conn:
        # Automatically create tables for local SQLite development
        await conn.run_sync(Base.metadata.create_all)
        
        def migrate_metadata_columns(sync_conn):
            from sqlalchemy import text
            for table in ["plans", "payments"]:
                try:
                    res = sync_conn.execute(text(f"PRAGMA table_info({table});")).fetchall()
                    cols = [r[1] for r in res]
                    if cols and "metadata" not in cols:
                        sync_conn.execute(text(f"ALTER TABLE {table} ADD COLUMN metadata JSON DEFAULT '{{}}';"))
                except Exception:
                    pass
        await conn.run_sync(migrate_metadata_columns)
