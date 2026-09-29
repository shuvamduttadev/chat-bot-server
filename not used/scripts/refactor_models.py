"""One-off conversion preserving the existing SQLModel table definitions."""
import ast
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for path in (root / "app/schemas").glob("*.py"):
    if path.name == "__init__.py":
        continue
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "sqlmodel":
            node.module = "sqlalchemy"
            node.names = [ast.alias(name=n) for n in ("JSON", "String", "ForeignKey")]
        if isinstance(node, ast.ClassDef):
            node.bases = [ast.Name(id="Base", ctx=ast.Load())]
            node.keywords = []
        if not isinstance(node, ast.AnnAssign):
            continue
        annotation = ast.unparse(node.annotation)
        value = node.value
        if isinstance(value, ast.Call) and ast.unparse(value.func) == "Relationship":
            value.func = ast.Name(id="relationship", ctx=ast.Load())
            for kw in list(value.keywords):
                if kw.arg == "sa_relationship_kwargs":
                    value.keywords.remove(kw)
                    value.keywords.extend(ast.keyword(arg=k.value, value=v) for k,v in zip(kw.value.keys, kw.value.values))
        else:
            args, keywords = [], []
            nullable = "Optional[" in annotation
            if isinstance(value, ast.Call):
                field = {k.arg:k.value for k in value.keywords}
                column = field.pop("sa_column", None)
                if column:
                    args = column.args
                    keywords = column.keywords
                    nullable = True  # Explicit Columns originally defaulted to nullable.
                for key, val in field.items():
                    if key == "foreign_key":
                        args.append(ast.Call(func=ast.Name(id="ForeignKey", ctx=ast.Load()), args=[val], keywords=[]))
                    elif key == "max_length":
                        args.insert(0, ast.Call(func=ast.Name(id="String", ctx=ast.Load()), args=[val], keywords=[]))
                    elif key == "sa_column_kwargs":
                        keywords.extend(ast.keyword(arg=k.value, value=v) for k,v in zip(val.keys, val.values))
                    elif key not in {"description"}:
                        keywords.append(ast.keyword(arg="default" if key == "default_factory" else key, value=val))
            elif value is not None:
                keywords.append(ast.keyword(arg="default", value=value))
            if any(k.arg == "primary_key" and isinstance(k.value, ast.Constant) and k.value.value for k in keywords):
                nullable = False
            if not any(k.arg == "nullable" for k in keywords):
                keywords.append(ast.keyword(arg="nullable", value=ast.Constant(value=nullable)))
            node.value = ast.Call(func=ast.Name(id="mapped_column", ctx=ast.Load()), args=args, keywords=keywords)
        node.annotation = ast.Subscript(value=ast.Name(id="Mapped", ctx=ast.Load()), slice=node.annotation, ctx=ast.Load())
    text = ast.unparse(ast.fix_missing_locations(tree))
    text = text.replace("JSONB)", 'JSON().with_variant(JSONB(), "postgresql"))').replace("JSONB,", 'JSON().with_variant(JSONB(), "postgresql"),')
    text = 'from sqlalchemy.orm import Mapped, mapped_column, relationship\nfrom app.db.base import Base\n' + text
    path.write_text(text + "\n", encoding="utf-8")
