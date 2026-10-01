import os
import subprocess
import sys
from pathlib import Path

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import inspect


def test_postgresql_migration_chain_renders_without_sqlmodel():
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-m", "scripts.db", "upgrade", "--sql"],
        cwd=root,
        env={**os.environ, "DATABASE_URL": "postgresql://unused:unused@localhost/unused"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "CREATE TABLE users" in result.stdout
    assert "ix_messages_conversation_created" in result.stdout
    assert "sqlmodel" not in result.stdout.lower()


def test_index_migration_upgrade_and_downgrade(session):
    script = ScriptDirectory.from_config(Config("alembic.ini"))
    revision = script.get_revision("6c92f130a801").module
    connection = session.connection()
    with Operations.context(MigrationContext.configure(connection)):
        revision.downgrade()
        assert "ix_messages_conversation_created" not in {
            index["name"] for index in inspect(connection).get_indexes("chatbot_messages")
        }
        revision.upgrade()
        assert "ix_messages_conversation_created" in {
            index["name"] for index in inspect(connection).get_indexes("chatbot_messages")
        }
