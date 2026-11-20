from sqlalchemy.engine import URL, make_url


def psycopg_async_url(database_url: str) -> URL:
    """Normalize PostgreSQL URLs for SQLAlchemy's async psycopg driver."""
    url = make_url(database_url)
    if url.drivername.split("+", 1)[0] in {"postgres", "postgresql"}:
        return url.set(drivername="postgresql+psycopg")
    return url
