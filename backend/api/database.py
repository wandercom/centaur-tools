from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .config import settings

pool_options = {"pool_size": 2, "max_overflow": 2} if settings.synthetic else {}
engine = create_async_engine(settings.database_url, echo=False, **pool_options)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncSession:
    async with async_session() as session:
        yield session
