from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import config


@lru_cache(maxsize=1)
def sessions():
    if not config.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured")
    url = config.DATABASE_URL
    if url.startswith("postgresql://") or url.startswith("postgresql+"):
        if "+psycopg" not in url:
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    engine = create_engine(url, pool_pre_ping=True)
    return sessionmaker(engine, expire_on_commit=False)
