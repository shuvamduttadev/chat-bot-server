"""Installed development-server entry point."""

import uvicorn


def server():
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True, reload_dirs=["app"])
