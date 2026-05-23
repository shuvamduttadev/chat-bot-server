import asyncio
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status, File, UploadFile
from sqlmodel import Session

from app.db.session import engine, get_session

from app.schemas.chatbot_ui_settings import ChatbotUISettings
from app.core.config import FRONTEND_URL, WIDGET_TOKEN_EXPIRE_DAYS
from app.types.api_response_types import APIResponse

from app.types.chatbot_types import ChatbotMessageResponse
from app.core.config import OPENAI_MODEL
import tempfile
from pathlib import Path
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_aws import BedrockEmbeddings
from langchain_qdrant import QdrantVectorStore
from app.core.openai_client import get_client

router = APIRouter(prefix="/chatbot/file", tags=["File"])

# pdf_path = Path.cwd() / "Notification_Recruitment_Specialist.pdf"

@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):

    # create temporary file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
        content = await file.read()
        temp_file.write(content)
        temp_path = temp_file.name

    # load pdf
    loader = PyPDFLoader(temp_path)
    documents = loader.load()

    text_chunking = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    document_chunks = text_chunking.split_documents(documents)

    embeddings = BedrockEmbeddings(
        model_id="amazon.titan-embed-text-v1",
        region_name="ap-south-1"
    )

    vector_store = qdrant = QdrantVectorStore.from_documents(
        document_chunks,
        embeddings,
        url="http://localhost:6333",
        # prefer_grpc=True,
        collection_name="my_documents",
    )

    return {
        "pages": document_chunks[12]
    }

@router.get("/test")
async def test_endpoint(message: str):

    try:

        # Initialize Embeddings
        embeddings = BedrockEmbeddings(
            model_id="amazon.titan-embed-text-v1",
            region_name="ap-south-1"
        )

        # Connect Existing Qdrant Collection
        vector_store = QdrantVectorStore.from_existing_collection(
            embedding=embeddings,
            collection_name="my_documents",
            url="http://localhost:6333",
        )

        # Similarity Search
        results = vector_store.similarity_search(
            query=message,
            k=2
        )

        # No Results
        if not results:
            return {
                "success": True,
                "message": "No relevant documents found",
                "results": []
            }

        # Build Context
        context = "\n\n".join([
            result.page_content
            for result in results
        ])

        # System Prompt
        SYSTEM_PROMPT = f"""
You are an intelligent AI assistant helping users by answering questions from uploaded documents.

Your primary goal is to provide direct, accurate, human-like answers based ONLY on the provided context.

STRICT RULES:

1. NEVER mention:
   - "context"
   - "provided context"
   - "the document says"
   - "the context does not specify"
   - "based on the information provided"
   - "according to the context"

2. NEVER explain your limitations.

3. NEVER reveal internal reasoning or retrieval process.

4. If the answer is unavailable:
   - simply say:
     "I could not find that information in the document."
   - DO NOT explain further.

5. Give clean, professional, natural responses.

6. If exact information exists:
   - answer directly
   - include important numbers, dates, eligibility, names, etc.
   - preserve factual accuracy.

7. If multiple answers exist:
   - summarize clearly using bullet points.

8. Do NOT hallucinate or invent information.

9. Keep responses concise but complete.

10. If the user asks greetings or casual questions:
   - respond naturally.

11. Maintain a helpful and professional tone.

12. If source metadata exists:
   - optionally mention page number naturally.
   Example:
   "The last date to apply is 15 June 2026 (Page 3)."

13. NEVER say:
   - "The answer is not present"
   - "The context does not mention"
   - "I do not have access"
   - "The uploaded content does not contain"

14. Your responses should feel like a real assistant, not a retrieval engine.


CONTEXT:
{context}
"""

        # Format Retrieved Documents
        formatted_results = []

        for result in results:

            formatted_results.append({
                "content": result.page_content,
                "metadata": result.metadata
            })

        # OpenAI Client
        client = get_client()

        # LLM Response
        response = await client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": message
                }
            ],
            stream=False,
        )

        # Final AI Answer
        ai_answer = response.choices[0].message.content

        return {
            "success": True,
            "query": message,
            "answer": ai_answer,
            "total_results": len(results),
            "results": formatted_results,
            "context": context
        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )