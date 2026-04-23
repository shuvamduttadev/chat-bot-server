from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import ALLOWED_ORIGINS, API_VERSION, APP_NAME
from app.core.logger import logger

@asynccontextmanager
async def lifespan(app: FastAPI):
    # This runs on startup
    logger.info("%s ready (version %s)", APP_NAME, API_VERSION)
    
    yield  # The app is now running and handling requests

    logger.info("%s Stopping (version %s)", APP_NAME, API_VERSION)
    
    # Optional: logic after the yield runs on shutdown

app = FastAPI(title=APP_NAME, version=API_VERSION, lifespan=lifespan)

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


# @app.on_event("startup")
# async def log_startup() -> None:
#     logger.info("%s ready (version %s)", APP_NAME, API_VERSION)
