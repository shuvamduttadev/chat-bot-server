from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
for folder in ("app", "worker", "tests"):
    for path in (root / folder).rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        text = text.replace("app.schemas.", "app.models.").replace("app.types.", "app.schemas.")
        text = text.replace("from sqlmodel import Session as SQLSession", "from sqlalchemy.orm import Session as SQLSession")
        text = text.replace("from sqlmodel import Session, select, create_engine", "from sqlalchemy import select, create_engine\nfrom sqlalchemy.orm import Session")
        text = text.replace("from sqlmodel import Session, select", "from sqlalchemy import select\nfrom sqlalchemy.orm import Session")
        text = text.replace("from sqlmodel import Session", "from sqlalchemy.orm import Session")
        text = text.replace(".exec(", ".scalars(")
        path.write_text(text, encoding="utf-8")
imports = []
for path in (root / "app/models").glob("*.py"):
    if path.name != "__init__.py":
        name = re.search(r"class (\w+)\(Base\)", path.read_text()).group(1)
        imports.append(f"from app.models.{path.stem} import {name}")
(root / "app/models/__init__.py").write_text('"""Register all ORM models on shared metadata."""\n' + '\n'.join(sorted(imports)) + '\n')
