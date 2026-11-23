from pydantic import BaseModel, Field


class Chunk(BaseModel):
    chunk_id: str
    tenant_id: str
    agent_id: str
    knowledge_base_id: str
    document_id: str
    document_version_id: str
    chunk_index: int
    content: str
    page: int | None = None
    section: str | None = None
    filename: str
    embedding: list[float] | None = None


class GraphEntity(BaseModel):
    name: str
    type: str


class GraphRelationship(BaseModel):
    source: str
    relation: str
    target: str
    confidence: float = Field(ge=0, le=1)
    evidence: str


class GraphExtraction(BaseModel):
    entities: list[GraphEntity]
    relationships: list[GraphRelationship]
