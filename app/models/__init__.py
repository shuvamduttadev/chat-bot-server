"""Register only the database models used by the AI service."""

from app.models.chatbot import Chatbot
from app.models.chatbot_file_chunks import ChatbotFileChunk
from app.models.chatbot_files import ChatbotFile
from app.models.ingestion_jobs import IngestionJob

__all__ = ["Chatbot", "ChatbotFile", "ChatbotFileChunk", "IngestionJob"]
