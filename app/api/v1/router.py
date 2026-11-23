from fastapi import APIRouter
from app.api.v1.endpoints.ai import router as ai_router
from app.api.v1.endpoints.agent_core import router as agent_core_router
from app.api.v1.endpoints.chat import router as chat_router
from app.api.v1.endpoints.mount import router as mount_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.invitations import router as invitations_router
from app.api.v1.endpoints.documents import router as documents_router

api_router = APIRouter()
api_router.include_router(ai_router)
api_router.include_router(agent_core_router)
api_router.include_router(chat_router)
api_router.include_router(mount_router, prefix="/mount")
api_router.include_router(auth_router)
api_router.include_router(invitations_router)
api_router.include_router(documents_router)
