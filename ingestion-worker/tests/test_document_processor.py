from app.document_processor import chunk_pages


def test_chunk_ids_are_deterministic():
    row = {
        "id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "document_id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
        "organization_id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
        "agent_id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
        "knowledge_base_id": "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee",
        "filename": "guide.pdf",
    }
    pages = [{"text": "A deterministic chunk.", "page": 1, "section": "Overview"}]
    first = chunk_pages(pages, row)
    second = chunk_pages(pages, row)
    assert first == second
    assert first[0]["chunk_id"] == "46fdb93b-a9b7-4d25-b6e1-50a3c36b5d4a"
