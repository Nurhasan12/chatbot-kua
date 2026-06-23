from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any


class ChatMessage(BaseModel):
    role: str = Field(..., description="'user' or 'assistant'")
    content: str = Field(..., description="Message content")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="User question")
    chat_history: Optional[List[ChatMessage]] = Field(
        default=[], description="Previous conversation messages"
    )
    session_id: Optional[str] = Field(
        default=None, description="Optional session ID for tracking"
    )


class SourceDocument(BaseModel):
    kategori: str
    pertanyaan: str
    jawaban: str
    tags: str


class ChatResponse(BaseModel):
    answer: str = Field(..., description="The assistant's answer")
    sources: List[SourceDocument] = Field(
        default=[], description="Retrieved source documents"
    )
    chat_history: List[ChatMessage] = Field(
        default=[], description="Updated conversation history"
    )
    session_id: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    llm_provider: str
    llm_model: str
    vectorstore_ready: bool
    total_documents: int
