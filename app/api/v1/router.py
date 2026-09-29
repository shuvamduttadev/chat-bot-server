from fastapi import APIRouter

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.chatbot_file import router as chatbot_file_router
from app.api.v1.endpoints.chatbot_ui import router as chat_ui_router
from app.api.v1.endpoints.chatbots import router as chatbots_router
from app.api.v1.endpoints.widget import router as widget_router

api_router = APIRouter(prefix="/v1")
api_router.include_router(auth_router)
api_router.include_router(chat_ui_router)
api_router.include_router(chatbots_router)
api_router.include_router(widget_router)
api_router.include_router(chatbot_file_router)
