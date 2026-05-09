from sqlmodel import SQLModel

# import all models here
from app.schemas.user import User
from app.schemas.chatbot import Chatbot
from app.schemas.chatbot_ui_settings import ChatbotUISettings
from app.schemas.chatbot_behavior_settings import ChatbotBehaviorSettings
# from app.schemas.chatbot_window_settings import ChatbotWindowSettings
from app.schemas.chatbot_limits import ChatbotLimits
from app.schemas.chatbot_analytics_settings import ChatbotAnalyticsSettings
from app.schemas.chatbot_conversations import ChatbotConversation
from app.schemas.chatbot_messages import ChatbotMessage