import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import API_VERSION, APP_NAME, WIDGET_CORS_ORIGINS
from app.core.logger import logger
from app.services.errors import ServiceError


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
    allow_origins=WIDGET_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    details = []

    for err in exc.errors():
        details.append({"field": err["loc"][-1], "message": err["msg"]})

    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Invalid input data",
                "details": details,
            },
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):

    if isinstance(exc.detail, dict):
        error_content = exc.detail
    else:
        error_content = {
            "code": "HTTP_ERROR",
            "message": str(exc.detail),
            "details": None,
        }

    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={
            "success": False,
            "error": error_content,
        },
    )


@app.exception_handler(ServiceError)
async def service_exception_handler(request: Request, exc: ServiceError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "error": {"code": exc.code, "message": exc.message}},
    )


app.include_router(api_router)


@app.get("/api/health")
async def api_health() -> dict:
    return {"status": "ok", "time": int(time.time())}


@app.get("/")
async def root() -> dict[str, str]:
    return {"status": "ok", "service": APP_NAME, "version": API_VERSION}
