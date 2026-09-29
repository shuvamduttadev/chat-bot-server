"""Shared SQLAlchemy metadata; import app.models to register tables."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
