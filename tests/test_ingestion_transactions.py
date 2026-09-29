from sqlalchemy import event

from app.services.auth_services import create_user
from app.services.chatbot_file_services import (
    add_chunk,
    create_chatbot_file,
    get_chunks_by_point_ids,
    set_file_status,
)
from app.services.chatbot_services import create_chatbot


def test_chunks_commit_together_and_deleted_files_are_not_retrieved(session):
    user = create_user(session, "files@example.com", "securePassword123")
    bot = create_chatbot(session, user_id=user.id, name="Documents")
    file = create_chatbot_file(
        session,
        chatbot_id=bot.id,
        file_name="sample.txt",
        original_file_name="sample.txt",
        s3_key="sample",
        s3_url="https://example.com/sample",
        mime_type="text/plain",
        file_extension="txt",
        file_size=5,
        content_hash="abc",
    )
    commits = []
    event.listen(session, "after_commit", lambda _: commits.append(True))
    for i in range(3):
        add_chunk(
            session,
            chatbot_id=bot.id,
            file_id=file.id,
            chunk_index=i,
            chunk_text=f"text {i}",
            token_count=2,
            embedding_model=None,
            qdrant_point_id=str(i),
            metadata={"page": i},
        )
    assert commits == []
    set_file_status(session, file_id=file.id, status="completed")
    assert len(commits) == 1
    chunks = get_chunks_by_point_ids(session, chatbot_id=bot.id, point_ids=["0", "1", "2"])
    assert len(chunks) == 3
    assert chunks[0].chunk_metadata["page"] == 0
    from app.services.chatbot_file_services import soft_delete_chatbot_file

    soft_delete_chatbot_file(session, chatbot_id=bot.id, file_id=file.id)
    assert get_chunks_by_point_ids(session, chatbot_id=bot.id, point_ids=["0", "1", "2"]) == []
