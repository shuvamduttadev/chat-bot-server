from app.schemas.documents import DocumentUploadUrlRequest


def test_document_upload_schema_accepts_supported_request():
    request = DocumentUploadUrlRequest(
        filename="product-guide.pdf",
        content_type="application/pdf",
        file_size=2500000,
    )
    assert request.filename == "product-guide.pdf"


def test_document_upload_schema_rejects_empty_filename():
    try:
        DocumentUploadUrlRequest(filename="", content_type="application/pdf", file_size=1)
    except Exception:
        return
    raise AssertionError("empty filename should fail")
