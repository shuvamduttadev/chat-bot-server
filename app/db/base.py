from sqlmodel import SQLModel

# import all models here
from app.schemas.user import User
from app.schemas.chatbot import Chatbot
from app.schemas.chatbot_ui_settings import ChatbotUISettings
from app.schemas.chatbot_behavior_settings import ChatbotBehaviorSettings
from app.schemas.chatbot_limits import ChatbotLimits
from app.schemas.chatbot_analytics_settings import ChatbotAnalyticsSettings
from app.schemas.chatbot_conversations import ChatbotConversation
from app.schemas.chatbot_messages import ChatbotMessage
from app.schemas.chatbot_widget import ChatbotWidget
from app.schemas.widget_token_registry import WidgetTokenRegistry
from app.schemas.chatbot_users import ChatbotUser
from app.schemas.users_auth_providers import UserAuthProvider
from app.schemas.chatbot_files import ChatbotFile
from app.schemas.chatbot_file_chunks import ChatbotFileChunk
from app.schemas.ingestion_jobs import IngestionJob
