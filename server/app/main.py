from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.v1.router import api_router
from .core.config import ALLOWED_ORIGINS, API_VERSION, APP_NAME
from .core.logger import logger


app = FastAPI(title=APP_NAME, version=API_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/")
async def root() -> dict[str, str]:
    return {"status": "ok", "service": APP_NAME, "version": API_VERSION}


@app.on_event("startup")
async def log_startup() -> None:
    logger.info("%s ready (version %s)", APP_NAME, API_VERSION)
