import json
from pathlib import Path

from sqlalchemy.dialects import postgresql

from app.db.base import Base
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"


def test_database_columns_preserved():
    before = json.loads((FIXTURES / "database_before.json").read_text())
    after = {
        t.name: {
            c.name: {
                "type": str(c.type.compile(dialect=postgresql.dialect())),
                "nullable": c.nullable,
                "primary_key": c.primary_key,
                "foreign_keys": sorted(f.target_fullname for f in c.foreign_keys),
            }
            for c in t.columns
        }
        for t in Base.metadata.tables.values()
    }
    assert after == before


def test_openapi_contract_preserved():
    before = json.loads((FIXTURES / "openapi_before.json").read_text())
    import copy

    after = copy.deepcopy(app.openapi())
    # These are the deliberate API changes in the AWS migration.
    assert "/v1/pusher/auth" not in after["paths"]
    before["paths"].pop("/v1/pusher/auth")
    after["paths"].pop("/v1/chatbot/widgets/message/stream")
    after["paths"].pop("/v1/chatbot/files/{chatbot_id}/{file_id}/download")
    for name in list(before["components"]["schemas"]):
        if "pusher_auth" in name:
            before["components"]["schemas"].pop(name)
    assert after == before
