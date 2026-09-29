"""One-off refactor edits, archived after use."""
from pathlib import Path
import re

def edit(name, old, new):
    path = Path(name)
    text = path.read_text(encoding="utf-8")
    assert old in text, (name, old)
    path.write_text(text.replace(old, new), encoding="utf-8")

edit("app/api/v1/endpoints/auth.py", "from app.schemas import user\n", "")
edit("app/api/v1/endpoints/auth.py", "async def ", "def ")
edit("app/services/auth_services.py", "    session.commit()\n    session.refresh(user)\n", "    session.flush()  # Obtain the ID; user and provider commit atomically.\n")
edit("app/services/widget_services.py", "    # Update last seen (Removed because field does not exist)\n    session.add(widget)\n    session.commit()\n", "    # Token verification is read-only; avoid a commit on every widget request.\n")
edit("app/services/widget_services.py", "    session.commit()\n    session.refresh(widget)\n", "    session.flush()  # Persist widget and token registry in one transaction.\n")
edit("app/services/widget_services.py", "    if not widget:\n        return None, None, None", "    if not widget or widget.chatbot_id != expected_chatbot_id or registry.widget_id != widget.id:\n        return None, None, None")
edit("app/services/widget_services.py", "    except ValueError:\n", "    except (ValueError, TypeError, AttributeError):\n")
edit("app/services/chatbot_file_services.py", "    session.commit()\n    session.refresh(chunk)\n", "    # The ingestion worker commits all chunks together with file completion.\n")
edit("app/services/chatbot_file_services.py", "    stmt = (\n        select(ChatbotFileChunk)\n", "    stmt = (\n        select(ChatbotFileChunk)\n        .join(ChatbotFile, ChatbotFile.id == ChatbotFileChunk.file_id)\n        .where(ChatbotFile.deleted_at.is_(None), ChatbotFile.status == 'completed')\n")
edit("app/core/openai_client.py", "def get_client() -> AsyncOpenAI:", "_client: AsyncOpenAI | None = None\n\n\ndef get_client() -> AsyncOpenAI:")
edit("app/core/openai_client.py", "    return AsyncOpenAI(", "    global _client\n    if _client is not None:\n        return _client\n    _client = AsyncOpenAI(")
p = Path("app/core/openai_client.py")
p.write_text(p.read_text() + '\n    return _client\n\n\nasync def close_client() -> None:\n    global _client\n    if _client is not None:\n        await _client.close()\n        _client = None\n')
edit("app/main.py", '    logger.info("%s Stopping (version %s)", APP_NAME, API_VERSION)', '    from app.core.openai_client import close_client\n    from app.db.session import engine\n    await close_client()\n    engine.dispose()\n    logger.info("%s Stopping (version %s)", APP_NAME, API_VERSION)')
edit("app/main.py", "        status_code=exc.status_code,", "        status_code=exc.status_code,\n        headers=exc.headers,")
# Use a synchronous route for blocking upload/database/SDK work. FastAPI runs it
# in its thread pool, keeping the async streaming event loop responsive.
edit("app/api/v1/endpoints/chatbot_file.py", "from app.core.config import EMBEDDING_MODEL", "from app.core.config import EMBEDDING_MODEL, MAX_FILE_MB")
edit("app/api/v1/endpoints/chatbot_file.py", "async def ", "def ")
edit("app/api/v1/endpoints/chatbot_file.py", "await upload.read(", "upload.file.read(")
edit("app/api/v1/endpoints/chatbot_file.py", "await upload.seek(", "upload.file.seek(")
edit("app/api/v1/endpoints/chatbot_file.py", "await _hash_and_size(", "_hash_and_size(")
edit("app/api/v1/endpoints/chatbot_file.py", "await run_in_threadpool(upload_fileobj,", "upload_fileobj(")
edit("app/api/v1/endpoints/chatbot_file.py", "        size += len(chunk)", "        size += len(chunk)\n        if size > MAX_FILE_MB * 1024 * 1024:\n            raise HTTPException(status_code=413, detail=f'File exceeds {MAX_FILE_MB} MB limit.')")
# ORM objects are deliberately serialized by column, never by relationships.
edit("app/api/v1/endpoints/widget.py", "from app.db.session import engine, get_session", "from app.db.session import engine, get_session\nfrom app.db.serialization import column_values, column_defaults")
edit("app/api/v1/endpoints/widget.py", "    chatbot_dict = chatbot.model_dump()", "    chatbot_dict = column_values(chatbot)")
edit("app/api/v1/endpoints/widget.py", "            ui=ui,", "            ui=column_values(ui) if chatbot.ui_settings else column_defaults(ChatbotUISettings),")
edit("app/api/v1/endpoints/widget.py", "    if not widget.id:", "    if not widget or not widget.id:")
edit("app/api/v1/endpoints/widget.py", "    # validate conversation exists and belongs to widget", "    if not widget:\n        raise HTTPException(status_code=403, detail='Invalid or expired widget token.')\n\n    # validate conversation exists and belongs to widget")
edit("app/api/v1/endpoints/widget.py", "    conversation = create_conversation_for_widget(", "    if not widget:\n        raise HTTPException(status_code=403, detail='Invalid or expired widget token.')\n\n    conversation = create_conversation_for_widget(")
edit("app/api/v1/endpoints/widget.py", "    conversations = get_conversations_by_widget(session, widget_id=widget.id)", "    if not widget:\n        raise HTTPException(status_code=403, detail='Invalid or expired widget token.')\n    conversations = get_conversations_by_widget(session, widget_id=widget.id)")
# Keep disabled routers out of the active module graph.
p = Path('app/api/v1/router.py')
p.write_text('\n'.join(line for line in p.read_text().splitlines() if not line.lstrip().startswith('#')) + '\n')
