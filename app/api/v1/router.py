from fastapi import APIRouter

from app.api.v1.endpoints.auth import router as auth_router
# from app.api.v1.endpoints.chat import router as chat_router
from app.api.v1.endpoints.chatbot_ui import router as chat_ui_router
# from app.api.v1.endpoints.chatbot_conversations import router as chatbot_conversations_router
# from app.api.v1.endpoints.chatbot_settings import router as chatbot_settings_router
from app.api.v1.endpoints.chatbots import router as chatbots_router
from app.api.v1.endpoints.widget import router as widget_router
from app.api.v1.endpoints.pusher import router as pusher_router
from app.api.v1.endpoints.chatbot_file import router as chatbot_file_router

api_router = APIRouter(prefix="/v1")
api_router.include_router(auth_router)
# api_router.include_router(chat_router)
api_router.include_router(chat_ui_router)
api_router.include_router(chatbots_router)
api_router.include_router(widget_router)
api_router.include_router(chatbot_file_router)
# api_router.include_router(chatbot_settings_router)
# api_router.include_router(chatbot_conversations_router)
api_router.include_router(pusher_router)
