"""Entrypoint for compatibility with existing uvicorn commands."""

import uvicorn

from app.main import app as app


def server():
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )


if __name__ == "__main__":
    server()
