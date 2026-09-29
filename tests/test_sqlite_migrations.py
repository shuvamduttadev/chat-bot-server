"""Exercise real migration files, rather than creating tables from ORM metadata."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.services.auth_services import create_user
from app.services.chatbot_file_services import create_chatbot_file
from app.services.chatbot_services import create_chatbot


def test_sqlite_upgrade_downgrade_and_revision(tmp_path):
    root = Path(__file__).resolve().parents[1]
    migrations = tmp_path / "alembic"
    shutil.copytree(root / "alembic", migrations)
    config = tmp_path / "alembic.ini"
    config.write_text(
        (root / "alembic.ini")
        .read_text()
        .replace("prepend_sys_path = %(here)s", f"prepend_sys_path = {root.as_posix()}")
    )
    url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    env = {**os.environ, "DATABASE_URL": url}

    def run(*args):
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", str(config), *args],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    run("upgrade", "head")
    engine = create_engine(url)
    assert len(inspect(engine).get_table_names()) == 16
    with Session(engine) as session:
        user = create_user(session, "sqlite@example.com", "securePassword123")
        bot = create_chatbot(session, user_id=user.id, name="SQLite")
        # Older revisions required this field; keep the fixture rollback-compatible.
        bot.auth_api_url = "https://example.com/auth"
        session.commit()
        record = create_chatbot_file(
            session,
            chatbot_id=bot.id,
            file_name="sample.txt",
            original_file_name="sample.txt",
            s3_key="sample",
            s3_url="https://example.com/sample",
            mime_type="text/plain",
            file_extension="txt",
            file_size=5,
            content_hash="hash",
        )
        assert record.chatbot_id == bot.id
    engine.dispose()
    # Only the additive index revision is reverted while user data exists.
    run("downgrade", "-1")
    run("upgrade", "head")
    # Full rollback is exercised only against this disposable database.
    run("downgrade", "base")
    run("upgrade", "head")
    # Introduce a disposable schema difference so autogeneration is exercised
    # even when a new committed revision has already reconciled column types.
    with engine.begin() as connection:
        connection.execute(text("DROP INDEX ix_messages_conversation_created"))
    engine.dispose()
    run("revision", "--autogenerate", "-m", "sqlite schema alignment")
    generated = next(migrations.glob("versions/*sqlite_schema_alignment.py"))
    assert "batch_alter_table" in generated.read_text()
    run("upgrade", "head")
    run("check")
