import uuid
from pydantic import BaseModel


class WidgetRegisterRequest(BaseModel):
    chatbot_id: uuid.UUID


class WidgetRegisterResponse(BaseModel):
    widget_id: uuid.UUID
    chatbot_id: uuid.UUID
    widget_token: str
    expires_at: int

