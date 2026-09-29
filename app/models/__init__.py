"""Register all ORM models on shared metadata."""

from app.models.chatbot import Chatbot
from app.models.chatbot_analytics_settings import ChatbotAnalyticsSettings
from app.models.chatbot_behavior_settings import ChatbotBehaviorSettings
from app.models.chatbot_conversations import ChatbotConversation
from app.models.chatbot_file_chunks import ChatbotFileChunk
from app.models.chatbot_files import ChatbotFile
from app.models.chatbot_limits import ChatbotLimits
from app.models.chatbot_messages import ChatbotMessage
from app.models.chatbot_ui_settings import ChatbotUISettings
from app.models.chatbot_users import ChatbotUser
from app.models.chatbot_widget import ChatbotWidget
from app.models.ingestion_jobs import IngestionJob
from app.models.user import User
from app.models.users_auth_providers import UserAuthProvider
from app.models.widget_token_registry import WidgetTokenRegistry
