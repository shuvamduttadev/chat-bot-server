"""Built-in, read-only tools exposed to the agent."""

import ast
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from langchain_core.tools import tool


@tool
def current_utc_time() -> str:
    """Return the current date and time in UTC."""
    return datetime.now(timezone.utc).isoformat()


@tool
def calculate(expression: str) -> str:
    """Calculate a short arithmetic expression using +, -, *, /, and parentheses."""
    if len(expression) > 100:
        raise ValueError("Expression is too long")

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            result = Decimal(str(node.value))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            result = value if isinstance(node.op, ast.UAdd) else -value
        elif isinstance(node, ast.BinOp) and isinstance(
            node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)
        ):
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Add):
                result = left + right
            elif isinstance(node.op, ast.Sub):
                result = left - right
            elif isinstance(node.op, ast.Mult):
                result = left * right
            else:
                result = left / right
        else:
            raise ValueError("Unsupported arithmetic expression")
        if not result.is_finite() or abs(result) > 1_000_000_000_000:
            raise ValueError("Result is out of range")
        return result

    try:
        return str(evaluate(ast.parse(expression, mode="eval").body))
    except (SyntaxError, InvalidOperation, ZeroDivisionError) as exc:
        raise ValueError("Invalid arithmetic expression") from exc
