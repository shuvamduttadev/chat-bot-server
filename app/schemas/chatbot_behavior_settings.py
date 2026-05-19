import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy.orm import Mapped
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

    temperature: float = Field(default=0.7)
    top_p: float = Field(default=1.0)

    enable_advanced_reasoning: bool = Field(default=False)
    system_role: Optional[str] = None

    persona_prompt: Optional[str] = None

    disable_auto_suggest_questions: bool = Field(default=False)

    no_answer_message: Optional[str] = None

    chatbot: Optional["Chatbot"] = Relationship(back_populates="behavior_settings")  # type: ignore

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column_kwargs={"onupdate": lambda: datetime.now(timezone.utc)}
    )