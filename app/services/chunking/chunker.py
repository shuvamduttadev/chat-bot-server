"""Bounded document splitting for embeddings."""

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import EMBEDDING_CHUNK_OVERLAP, EMBEDDING_CHUNK_SIZE, MAX_DOCUMENT_CHUNKS


def split_documents(documents: list):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=EMBEDDING_CHUNK_SIZE,
        chunk_overlap=EMBEDDING_CHUNK_OVERLAP,
    )
    chunks = splitter.split_documents(documents)
    if not chunks or len(chunks) > MAX_DOCUMENT_CHUNKS:
        raise ValueError(f"Document must contain 1 to {MAX_DOCUMENT_CHUNKS} chunks")
    return chunks
