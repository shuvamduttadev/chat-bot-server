# Archived material

This directory preserves unused material; it is excluded from tests, linting,
package builds, and Docker images. Files here are not maintained or executable
parts of the application.

- `app/api/v1/endpoints/`: routers already disabled in the original router;
  several referenced missing helpers or database fields.
- `app/repositories/`, `app/utils/`, `app/tests/`: empty placeholders after test consolidation.
- `src/`: unused package stub; the installed package now contains `app` and `worker`.
- `reference/`, PDF, planning notes: reference material, not runtime assets.
- `start.txt`: preserved including pre-existing local edits.
- `db_migration.py`, `db_upgrade.py`: replaced by `python -m scripts.db`.
- `scripts/`: one-time ORM refactoring utilities, retained only for reference.
- `.github/workflows/`: commented deployment workflow and Terraform workflow
  referencing a nonexistent Terraform directory.
- `docker-compose.yml`: previous incomplete local stack.

Deployment assets are maintained in `deployment/`. Runtime history and uploads
remain in their original locations.

- `app/core/openai_client.py`, Pusher service and auth endpoint: replaced by
  LangChain Bedrock, SNS events, and the authenticated SSE route.
