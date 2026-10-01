"""Load supported S3 document types after download."""

from pathlib import Path

from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader, TextLoader


def load_documents(path: Path, extension: str):
    if extension == "pdf":
        return PyPDFLoader(str(path)).load()
    if extension == "docx":
        return Docx2txtLoader(str(path)).load()
    if extension == "txt":
        return TextLoader(str(path), autodetect_encoding=True).load()
    raise ValueError(f"Unsupported extension: {extension}")


def page_count(documents: list) -> int | None:
    pages = {page for doc in documents if isinstance((page := doc.metadata.get("page")), int)}
    return max(pages) + 1 if pages else None
