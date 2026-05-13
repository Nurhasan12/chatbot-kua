import logging
from fastapi import APIRouter, HTTPException
from backend.models.schemas import (
    ChatRequest,
    ChatResponse,
    ChatMessage,
    HealthResponse,
    SourceDocument,
)
from backend.app.rag_chain import get_rag_chain
from backend.core.config import get_settings
from backend.core.vectorstore import get_or_create_vectorstore

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["Chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """
    Main chat endpoint. Accepts a user message + optional chat history
    and returns the AI answer with source documents.
    """
    try:
        rag = get_rag_chain()

        # Convert Pydantic models to dict for internal use
        history = [
            {"role": msg.role, "content": msg.content}
            for msg in (request.chat_history or [])
        ]

        result = rag.chat(
            user_message=request.message,
            chat_history=history,
        )

        # Build response
        sources = [SourceDocument(**s) for s in result.get("sources", [])]
        updated_history = [
            ChatMessage(role=m["role"], content=m["content"])
            for m in result.get("chat_history", [])
        ]

        return ChatResponse(
            answer=result["answer"],
            sources=sources,
            chat_history=updated_history,
            session_id=request.session_id,
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Chat error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error. Please try again.")


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint - verifies LLM and vector store status."""
    settings = get_settings()
    try:
        vs = get_or_create_vectorstore()
        doc_count = vs._collection.count()
        vs_ready = doc_count > 0
    except Exception:
        vs_ready = False
        doc_count = 0

    return HealthResponse(
        status="ok",
        llm_provider=settings.llm_provider,
        llm_model=settings.llm_model,
        vectorstore_ready=vs_ready,
        total_documents=doc_count,
    )


@router.delete("/chat/clear")
async def clear_chat():
    """Clear conversation (client-side history only, stateless backend)."""
    return {"message": "Chat history cleared. Start a new conversation!"}
