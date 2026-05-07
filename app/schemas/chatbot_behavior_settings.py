from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot

class ChatbotBehaviorSettings(SQLModel, table=True):
    __tablename__ = "chatbot_behavior_settings"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", unique=True)

    tone: Optional[str] = Field(default="default")
    language_proficiency: Optional[str] = Field(default="default")
    personality_traits: Optional[str] = Field(default="default")
    humor_level: Optional[str] = Field(default="default")
    emotional_expression: Optional[str] = Field(default="default")
    response_complexity: Optional[str] = Field(default="default")

    input_language: Optional[str] = Field(default="default")
    output_language: Optional[str] = Field(default="default")

    response_source: str = Field(default="own_content")  # own_content / openai / hybrid

    enable_advanced_reasoning: bool = Field(default=False)
    system_role: Optional[str] = None

    persona_prompt: Optional[str] = None

    disable_auto_suggest_questions: bool = Field(default=False)
    show_typing_indicator: bool = Field(default=True)

    allow_file_upload: bool = Field(default=False)
    allow_voice_to_text: bool = Field(default=False)

    no_answer_message: Optional[str] = None

    chatbot: Optional[Chatbot] = Relationship(back_populates="behavior_settings")  # type: ignore