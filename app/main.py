from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi import Request


from app.api.v1.router import api_router
from app.core.config import ALLOWED_ORIGINS, API_VERSION, APP_NAME
from app.core.logger import logger
import time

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

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    details = []

    for err in exc.errors():
        details.append({
            "field": err["loc"][-1],
            "message": err["msg"]
        })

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
        content={
            "success": False,
            "error": error_content,
        },
    )

app.include_router(api_router)

@app.get("/api/health")
async def api_health() -> dict:
    return {"status": "ok", "time": int(time.time())}


@app.get("/")
async def root() -> dict[str, str]:
    return {"status": "ok", "service": APP_NAME, "version": API_VERSION}



# class Colors(BaseModel):
#     primary: str
#     primaryDark: str
#     accent: str
#     surface: str
#     surfaceAlt: str
#     border: str
#     text: str
#     muted: str


# class Widget(BaseModel):
#     position: str
#     width: int
#     height: int
#     expandedWidth: int
#     expandedHeight: int
#     autoOpen: bool
#     autoOpenDelayMs: int


# class Features(BaseModel):
#     showExpandButton: bool
#     showChatMenuButton: bool
#     chatMenuOptions: List[str]
#     showCopyButton: bool
#     showFeedbackButtons: bool
#     showAttachmentButton: bool
#     showMicButton: bool


# class AppConfig(BaseModel):
#     appId: str
#     endpoint: str
#     title: str
#     subtitle: str
#     logo: str
#     greeting: str
#     colors: Colors
#     widget: Widget
#     features: Features


# @app.get("/get-app/{app_id}", response_model=AppConfig)
# async def get_app(app_id: str):
#     return {
#         "appId": app_id,
#         "endpoint": "http://localhost:8000",
#         "title": "Vicky S",
#         "subtitle": "Support Specialist",
#         "logo": "https://www.codesfolio.com/_next/image?url=%2Fimages%2Fcodesfolio-logo.png&w=128&q=75",
#         "greeting": "Hello! How can I help you today?",
#         "colors": {
#             "primary": "#2563EB",        # Blue 600
#             "primaryDark": "#1E40AF",    # Blue 800
#             "accent": "#DBEAFE",         # Blue 100
#             "surface": "#FFFFFF",
#             "surfaceAlt": "#F0F9FF",     # Light blue tint
#             "border": "#BFDBFE",         # Blue 200
#             "text": "#0F172A",           # Dark slate
#             "muted": "#64748B"           # Slate gray
#         },
#         "widget": {
#             "position": "bottom-right",
#             "width": 420,
#             "height": 720,
#             "expandedWidth": 580,
#             "expandedHeight": 820,
#             "autoOpen": True,
#             "autoOpenDelayMs": 1200
#         },
#         "features": {
#             "showExpandButton": True,
#             "showChatMenuButton": True,
#             "chatMenuOptions": ["clear", "delete", "share"],
#             "showCopyButton": True,
#             "showFeedbackButtons": True,
#             "showAttachmentButton": True,
#             "showMicButton": True
#         }
#     }

# # @app.on_event("startup")
# # async def log_startup() -> None:
# #     logger.info("%s ready (version %s)", APP_NAME, API_VERSION)
