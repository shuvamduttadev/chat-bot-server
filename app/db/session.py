from sqlmodel import create_engine, Session
from app.core.config import DATABASE_URL
from app.db import base

engine = create_engine(
    DATABASE_URL,
    echo=True,              # ✅ log SQL queries for debugging
    pool_pre_ping=True,     # ✅ checks if connection is alive
    pool_recycle=300,       # ✅ refresh connection every 5 minutes
)

def get_session():
    with Session(engine) as session:
        yield session