from pydantic import BaseModel, Field


class DocumentUploadUrlRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=500)
    content_type: str = Field(min_length=1, max_length=150)
    file_size: int = Field(gt=0)


class DocumentUploadUrlResponse(BaseModel):
    document_id: str
    document_version_id: str
    upload_url: str
    object_key: str
    expires_in: int
    status: str
