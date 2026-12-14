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


# --- Authentication Schemas ---
class UserRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=4)


class UserLoginRequest(BaseModel):
    username: str
    password: str


class UserLoginResponse(BaseModel):
    token: str
    username: str
    role: str
    user_id: int


# --- Chat Session Schemas ---
class CreateSessionRequest(BaseModel):
    title: Optional[str] = "Percakapan Baru"


class ChatSessionResponse(BaseModel):
    id: str
    title: str
    created_at: str


# --- Admin Schemas ---
class AdminStatsResponse(BaseModel):
    total_users: int
    total_dataset_items: int
    total_schedule_couples: int = 0


class DatasetItem(BaseModel):
    id: Optional[int] = None
    kategori: str = Field(..., min_length=1)
    pertanyaan: str = Field(..., min_length=1)
    jawaban: str = Field(..., min_length=1)
    tags: List[str] = Field(default=[])


class ScheduleDayUpdateRequest(BaseModel):
    tanggal: str = Field(..., description="YYYY-MM-DD date string")
    jumlah_jadwal: int = Field(default=0, ge=0, le=500)
    status: str = Field(..., description="'ADA JADWAL' | 'KOSONG' | 'TIDAK ADA DATA'")
    keterangan: str = ""


class ScheduleResetRequest(BaseModel):
    month: Optional[str] = Field(default=None, description="Optional YYYY-MM month filter")

