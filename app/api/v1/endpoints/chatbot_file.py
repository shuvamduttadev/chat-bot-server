import asyncio
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status, File, UploadFile, Query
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
from langchain_google_genai import GoogleGenerativeAIEmbeddings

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

    text_chunking = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=500)
    document_chunks = text_chunking.split_documents(documents)

    embeddings = BedrockEmbeddings(
        model_id="amazon.titan-embed-text-v2:0",
        region_name="ap-south-1"
    )

    vector_store = qdrant = QdrantVectorStore.from_documents(
        document_chunks,
        embeddings,
        url="http://localhost:6333",
        # prefer_grpc=True,
        collection_name="my_documents",
        force_recreate=True
    )

    return {
        "pages": document_chunks[12]
    }





@router.get("/test")
async def test_endpoint(
    message: str = Query(..., min_length=1)
):

    try:

        # Embeddings
        embeddings = BedrockEmbeddings(
            model_id="amazon.titan-embed-text-v2:0",
            region_name="ap-south-1"
        )

        # Existing Vector Store
        vector_store = QdrantVectorStore.from_existing_collection(
            embedding=embeddings,
            collection_name="my_documents",
            url="http://localhost:6333"
        )

        # Better Retrieval Query
        enhanced_query = f"""
User Question:
{message}

Focus on:
- totals
- summary rows
- important numbers
- statistics
- tables
- final values
"""

        # Similarity Search
        results = vector_store.similarity_search(
            query=enhanced_query,
            k=5
        )

        # No Results
        if not results:

            return {
                "success": True,
                "answer": "I could not find any information related to this.",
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

Your goal is to provide accurate, direct, natural answers.

IMPORTANT INSTRUCTIONS:

1. Carefully analyze:
   - tables
   - totals
   - statistics
   - vacancy counts
   - numerical values

2. When multiple numbers exist:
   - identify the FINAL TOTAL correctly
   - avoid selecting random nearby numbers

3. In vacancy/job tables:
   - category-wise numbers may appear first
   - overall totals usually appear in TOTAL rows

4. Pay special attention to:
   - TOTAL
   - Grand Total
   - Overall Total
   - Summary rows

5. Think carefully before answering numerical questions.

STRICT RULES:

- Never hallucinate
- Never invent information
- Never mention:
  - context
  - retrieval
  - uploaded documents
  - provided information

- If answer unavailable:
  Reply ONLY:
  "I could not find any information related to this."

- Keep answers concise and professional.

CONTEXT:
{context}
"""

        # OpenAI Client
        client = get_client()

        # models = await client.models.list()

        # model_list = []

        # for model in models.data:

        #     model_list.append({
        #         "id": model.id,
        #         "object": model.object,
        #         "owned_by": model.owned_by
        #     })

        # return {
        #     "success": True,
        #     "models": model_list
        # }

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
            temperature=0,
            stream=False,
        )

        ai_answer = response.choices[0].message.content

        # Retrieved Docs
        formatted_results = []

        for result in results:

            formatted_results.append({
                "content": result.page_content,
                "metadata": result.metadata
            })

        return {
            "success": True,
            "query": message,
            "answer": ai_answer,
            "total_results": len(results),
            "results": formatted_results
        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )