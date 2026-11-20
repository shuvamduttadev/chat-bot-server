import asyncio
from collections.abc import AsyncGenerator
import logging
import selectors
import sys

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import DATABASE_URL
from app.db.url import psycopg_async_url


logger = logging.getLogger(__name__)
engine: AsyncEngine = create_async_engine(
    psycopg_async_url(DATABASE_URL),
    pool_pre_ping=True,
)
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as db:
        try:
            yield db
        except Exception:
            await db.rollback()
            raise


async def async_main() -> None:
    """Run a small database connectivity check when this module is executed directly."""
    async with engine.connect() as connection:
        result = await connection.execute(text("select 'hello world'"))
        logger.info("Database connectivity check: %s", result.fetchall())


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.run(
            async_main(),
            loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
        )
    else:
        asyncio.run(async_main())