import pytest
import uuid
from fastapi.testclient import TestClient
from sqlmodel import Session, select, create_engine

from app.main import app
from app.api.v1.deps import get_current_user_id
from app.db.session import get_session
from app.schemas.user import User
from app.schemas.users_auth_providers import UserAuthProvider
from app.schemas.chatbot import Chatbot
from app.schemas.chatbot_ui_settings import ChatbotUISettings
from app.services.auth_services import create_user
from app.services.chatbot_services import create_chatbot


@pytest.fixture(name="db_session")
def db_session_fixture():
    # Use isolated SQLite in-memory database
    engine = create_engine("sqlite:///:memory:")
    
    # Create only the required tables to avoid JSONB postgres-specific compile issues with other tables
    User.metadata.tables["users"].create(engine)
    UserAuthProvider.metadata.tables["user_auth_providers"].create(engine)
    Chatbot.metadata.tables["chatbots"].create(engine)
    ChatbotUISettings.metadata.tables["chatbot_ui_settings"].create(engine)
    
    with Session(engine) as session:
        yield session


@pytest.fixture(name="test_data")
def test_data_fixture(db_session: Session):
    # Create a user
    user = create_user(db_session, "appearance_test@example.com", "securePassword123", "Appearance Reviewer")
    
    # Create a chatbot
    chatbot = create_chatbot(
        session=db_session,
        user_id=user.id,
        name="Appearance Bot"
    )
    
    # Verify/create UI settings
    from app.services.chatbot_ui_services import get_or_create_ui_settings
    ui_settings = get_or_create_ui_settings(db_session, chatbot.id)
    
    return {
        "user": user,
        "chatbot": chatbot,
        "ui_settings": ui_settings
    }


def test_get_chatbot_appearance(db_session: Session, test_data: dict):
    # Setup test client with dependency overrides
    client = TestClient(app)
    app.dependency_overrides[get_current_user_id] = lambda: test_data["user"].id
    app.dependency_overrides[get_session] = lambda: db_session

    try:
        # When: We retrieve the chatbot appearance settings
        chatbot_id = test_data["chatbot"].id
        response = client.get(f"/api/v1/chatbot/appearance/{chatbot_id}")

        # Then: Request was successful
        assert response.status_code == 200
        payload = response.json()
        assert payload["success"] is True
        assert payload["message"] == "Chatbot appearance retrieved successfully"
        
        # Then: Check property mappings are populated correctly in Response model
        data = payload["data"]
        assert data["primary_color"] == "#2563EB"
        assert data["text_color"] == "#0F172A"
        assert data["brand_welcome_message"] == "Hello How can I help you?"
        
        # Verify property mappings (from DB columns -> API Response fields)
        assert data["chat_height"] == 720            # mapped from chat_window_height
        assert data["chat_width"] == 420             # mapped from chat_window_width
        assert data["chat_icon_size"] == 56          # mapped from chat_button_size
        assert data["hide_tooltip"] is True          # mapped from tooltip_show = False (negated)
        assert data["show_window_expand_collapse"] is True # mapped from show_window_expand_button

    finally:
        # Clear dependency overrides after test
        app.dependency_overrides.clear()


def test_update_chatbot_appearance(db_session: Session, test_data: dict):
    # Setup test client with dependency overrides
    client = TestClient(app)
    app.dependency_overrides[get_current_user_id] = lambda: test_data["user"].id
    app.dependency_overrides[get_session] = lambda: db_session

    try:
        chatbot_id = test_data["chatbot"].id
        
        # When: We update fields on the chatbot appearance using Form-data
        update_payload = {
            "primary_color": "#FF5733",
            "text_color": "#1A1A1A",
            "brand_welcome_message": "Welcome back!",
            "chat_height": 800,
            "chat_width": 500,
            "chat_icon_size": 64,
            "hide_tooltip": False, # this should set tooltip_show = True in the database
            "show_window_expand_collapse": False
        }
        
        response = client.put(
            f"/api/v1/chatbot/appearance/{chatbot_id}",
            data=update_payload
        )

        # Then: Request was successful
        assert response.status_code == 200
        payload = response.json()
        assert payload["success"] is True
        
        # Then: Check response properties match
        data = payload["data"]
        assert data["primary_color"] == "#FF5733"
        assert data["text_color"] == "#1A1A1A"
        assert data["chat_height"] == 800
        assert data["chat_width"] == 500
        assert data["chat_icon_size"] == 64
        assert data["hide_tooltip"] is False
        assert data["show_window_expand_collapse"] is False

        # Then: Query DB directly to verify true columns were updated correctly
        db_session.expire_all() # clear SQLModel cache to get fresh DB state
        statement = select(ChatbotUISettings).where(ChatbotUISettings.chatbot_id == chatbot_id)
        settings = db_session.exec(statement).one()
        
        assert settings.chat_window_height == 800
        assert settings.chat_window_width == 500
        assert settings.chat_button_size == 64
        assert settings.tooltip_show is True # Negation of hide_tooltip: False
        assert settings.show_window_expand_button is False

        # Then: Verify derived colors are correctly updated and saved
        assert settings.primary_color_dark is not None
        assert settings.primary_color_light is not None
        assert settings.border_color is not None
        assert settings.border_color_dark is not None
        assert settings.text_color_dark == "#1A1A1A"
        assert settings.text_color_light is not None

    finally:
        # Clear dependency overrides after test
        app.dependency_overrides.clear()
