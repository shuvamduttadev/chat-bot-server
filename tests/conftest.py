"""Never connect tests to the database or services configured in local .env."""

import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["QDRANT_URL"] = ""
os.environ["JWT_SECRET_KEY"] = "test-only-secret-01234567890123456789"
os.environ["WIDGET_SECRET_KEY"] = "test-only-widget-01234567890123456789"

os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"
os.environ["BEDROCK_CHAT_MODEL_ID"] = "amazon.nova-lite-v1:0"
os.environ["AWS_SNS_TOPIC_ARN"] = "arn:aws:sns:us-east-1:123456789012:test-chat"

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    engine.dispose()


@pytest.fixture
def db_session(session):
    return session
