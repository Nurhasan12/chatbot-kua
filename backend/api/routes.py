import logging
import os
import json
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Header, Depends, status, UploadFile, File

from backend.models.schemas import (
    ChatMessage,
    ChatRequest,
    ChatResponse,
    HealthResponse,
    SourceDocument,
    # New Auth Schemas
    UserRegisterRequest,
    UserLoginRequest,
    UserLoginResponse,
    # New Chat Session Schemas
    CreateSessionRequest,
    ChatSessionResponse,
    # New Admin Schemas
    AdminStatsResponse,
    DatasetItem,
)
from backend.app.rag_chain import get_rag_chain, reload_rag_chain
from backend.core.config import get_settings
from backend.core.vectorstore import get_or_create_vectorstore, rebuild_vectorstore
from backend.core.database import (
    register_user,
    authenticate_user,
    create_session,
    verify_token,
    delete_session,
    get_user_count,
    create_chat_session,
    get_chat_sessions,
    get_chat_session,
    update_chat_session_title,
    delete_chat_session,
    add_chat_message,
    get_chat_messages,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["Chatbot"])

# ─── Auth Dependency ──────────────────────────────────────────────────────────
async def get_current_user(authorization: Optional[str] = Header(None)):
    """Retrieve user context based on Bearer Token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token otentikasi tidak ditemukan atau tidak valid.",
        )
    token = authorization.split(" ")[1]
    user = verify_token(token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesi telah kedaluwarsa. Silakan login kembali.",
        )
    return user

async def get_current_admin(user: dict = Depends(get_current_user)):
    """Enforce admin-only access."""
    if user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses ditolak. Endpoint ini hanya untuk Admin.",
        )
    return user

# ─── Authentication Routes ─────────────────────────────────────────────────────
@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
async def register(req: UserRegisterRequest):
    """Register a new user account."""
    user_id = register_user(req.username, req.password)
    if user_id is None:
        raise HTTPException(
            status_code=400,
            detail="Username sudah digunakan. Silakan pilih username lain.",
        )
    return {"message": "Akun berhasil didaftarkan! Silakan login."}

@router.post("/auth/login", response_model=UserLoginResponse)
async def login(req: UserLoginRequest):
    """Authenticate and issue a session token."""
    user = authenticate_user(req.username, req.password)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Username atau password salah.",
        )
    token = create_session(user["id"])
    return UserLoginResponse(
        token=token,
        username=user["username"],
        role=user["role"],
        user_id=user["id"],
    )

@router.post("/auth/logout")
async def logout(authorization: Optional[str] = Header(None)):
    """Log out the current user by deleting their session token."""
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
        delete_session(token)
    return {"message": "Berhasil logout."}

# ─── User Chat Session Routes ───────────────────────────────────────────────
@router.post("/chat/sessions", response_model=ChatSessionResponse)
async def create_session_endpoint(
    req: CreateSessionRequest, user: dict = Depends(get_current_user)
):
    """Create a new chat session for the current user."""
    session = create_chat_session(user["id"], req.title)
    # Add an initial assistant greeting message to database
    welcome_text = f"Halo {user['username']}, saya Saka. Ada yang bisa saya bantu hari ini?"
    add_chat_message(session["id"], "assistant", welcome_text)
    
    # Retrieve to get the created_at timestamp
    session_details = get_chat_session(session["id"])
    return ChatSessionResponse(
        id=session_details["id"],
        title=session_details["title"],
        created_at=session_details["created_at"],
    )

@router.get("/chat/sessions", response_model=List[ChatSessionResponse])
async def list_sessions_endpoint(user: dict = Depends(get_current_user)):
    """List all chat sessions belonging to the logged-in user."""
    sessions = get_chat_sessions(user["id"])
    return [
        ChatSessionResponse(
            id=s["id"],
            title=s["title"],
            created_at=s["created_at"],
        )
        for s in sessions
    ]

@router.delete("/chat/sessions/{session_id}")
async def delete_session_endpoint(
    session_id: str, user: dict = Depends(get_current_user)
):
    """Delete a chat session."""
    success = delete_chat_session(session_id, user["id"])
    if not success:
        raise HTTPException(
            status_code=404, detail="Sesi obrolan tidak ditemukan atau bukan milik Anda."
        )
    return {"message": "Sesi obrolan berhasil dihapus."}

@router.get("/chat/sessions/{session_id}/messages", response_model=List[ChatMessage])
async def get_messages_endpoint(
    session_id: str, user: dict = Depends(get_current_user)
):
    """Get all messages in a specific chat session."""
    session = get_chat_session(session_id)
    if not session or session["user_id"] != user["id"]:
        raise HTTPException(
            status_code=404, detail="Sesi obrolan tidak ditemukan atau bukan milik Anda."
        )
    messages = get_chat_messages(session_id)
    return [
        ChatMessage(role=m["role"], content=m["content"])
        for m in messages
    ]

@router.post("/chat/sessions/{session_id}/messages", response_model=ChatResponse)
async def post_message_endpoint(
    session_id: str, request: ChatRequest, user: dict = Depends(get_current_user)
):
    """
    Send a message within an existing chat session.
    Retrieves previous message history from the database to contextualize the RAG query,
    saves the user query, generates a response, saves the reply with sources, and returns the response.
    """
    # 1. Verify session ownership
    session = get_chat_session(session_id)
    if not session or session["user_id"] != user["id"]:
        raise HTTPException(
            status_code=404, detail="Sesi obrolan tidak ditemukan atau bukan milik Anda."
        )

    # 2. Get past messages for this session from DB for LangChain history context
    history_records = get_chat_messages(session_id)
    history_list = [
        {"role": h["role"], "content": h["content"]}
        for h in history_records
    ]

    try:
        rag = get_rag_chain()
        
        # 3. Call RAG chain
        result = rag.chat(
            user_message=request.message,
            chat_history=history_list,
        )

        # Extract sources and format
        sources = [
            SourceDocument(
                kategori=s.get("kategori", ""),
                pertanyaan=s.get("pertanyaan", ""),
                jawaban=s.get("jawaban", ""),
                tags=s.get("tags", ""),
            )
            for s in result.get("sources", [])
        ]

        # 4. Save user message to database
        add_chat_message(session_id, "user", request.message)

        # Automatically update session title based on the first question
        if session.get("title") == "Percakapan Baru" or len(history_records) <= 1:
            clean_title = request.message.strip().replace("\n", " ")
            if len(clean_title) > 32:
                clean_title = clean_title[:32].rstrip() + "..."
            if clean_title:
                update_chat_session_title(session_id, user["id"], clean_title)
        
        # 5. Save assistant reply & sources to database
        add_chat_message(session_id, "assistant", result["answer"], result.get("sources", []))

        # 6. Retrieve full updated message list
        updated_history_records = get_chat_messages(session_id)
        updated_history = [
            ChatMessage(role=m["role"], content=m["content"])
            for m in updated_history_records
        ]

        return ChatResponse(
            answer=result["answer"],
            sources=sources,
            chat_history=updated_history,
            session_id=session_id,
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Chat session error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail="Terjadi kesalahan internal server."
        )

# ─── Dataset Helpers ───────────────────────────────────────────────────────────
def read_dataset_file() -> list:
    settings = get_settings()
    if not os.path.exists(settings.dataset_path):
        return []
    with open(settings.dataset_path, "r", encoding="utf-8") as f:
        return json.load(f)

def write_dataset_file(data: list):
    settings = get_settings()
    os.makedirs(os.path.dirname(settings.dataset_path), exist_ok=True)
    with open(settings.dataset_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def parse_excel_dataset(file_bytes: bytes) -> list:
    """Parse an Excel file using openpyxl, resilient to header names."""
    import openpyxl
    from io import BytesIO
    
    wb = openpyxl.load_workbook(filename=BytesIO(file_bytes), read_only=True)
    sheet = wb.active
    
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        return []
        
    headers = [str(h).strip().lower() if h is not None else "" for h in rows[0]]
    
    # Try case-insensitive matching
    try:
        cat_idx = headers.index("kategori")
    except ValueError:
        cat_idx = -1
        
    try:
        q_idx = headers.index("pertanyaan")
    except ValueError:
        q_idx = -1
        
    try:
        a_idx = headers.index("jawaban")
    except ValueError:
        a_idx = -1
        
    try:
        t_idx = headers.index("tags")
    except ValueError:
        t_idx = -1
        
    # If not found, fall back to index columns (0=kategori, 1=pertanyaan, 2=jawaban, 3=tags)
    if cat_idx == -1 or q_idx == -1 or a_idx == -1:
        cat_idx = 0 if len(headers) > 0 else -1
        q_idx = 1 if len(headers) > 1 else -1
        a_idx = 2 if len(headers) > 2 else -1
        t_idx = 3 if len(headers) > 3 else -1
        
    parsed_items = []
    for row in rows[1:]:
        if not any(row):  # skip blank lines
            continue
            
        kategori = str(row[cat_idx]).strip() if cat_idx != -1 and cat_idx < len(row) and row[cat_idx] is not None else "Umum"
        pertanyaan = str(row[q_idx]).strip() if q_idx != -1 and q_idx < len(row) and row[q_idx] is not None else ""
        jawaban = str(row[a_idx]).strip() if a_idx != -1 and a_idx < len(row) and row[a_idx] is not None else ""
        tags_raw = str(row[t_idx]).strip() if t_idx != -1 and t_idx < len(row) and row[t_idx] is not None else ""
        
        # Split tags
        tags = [t.strip() for t in tags_raw.split(",") if t.strip()] if tags_raw else []
        
        if pertanyaan and jawaban:
            parsed_items.append({
                "kategori": kategori,
                "pertanyaan": pertanyaan,
                "jawaban": jawaban,
                "tags": tags
            })
            
    return parsed_items


@router.post("/admin/dataset/upload")
async def upload_excel_dataset(
    file: UploadFile = File(...),
    admin: dict = Depends(get_current_admin)
):
    """Upload an Excel file (.xlsx) containing QA dataset items."""
    if not file.filename.endswith((".xlsx", ".xls")):
        raise HTTPException(
            status_code=400, detail="Format file tidak didukung. Harus berupa file .xlsx atau .xls"
        )
        
    try:
        file_bytes = await file.read()
        new_items = parse_excel_dataset(file_bytes)
        
        if not new_items:
            raise HTTPException(
                status_code=400, detail="Format tabel salah atau tidak ada data tanya-jawab valid ditemukan. Pastikan kolom memiliki header: Kategori, Pertanyaan, Jawaban, Tags."
            )
            
        dataset = read_dataset_file()
        next_id = max([item.get("id", 0) for item in dataset]) + 1 if dataset else 1
        
        for item in new_items:
            item["id"] = next_id
            dataset.append(item)
            next_id += 1
            
        write_dataset_file(dataset)
        
        # Trigger RAG/Chroma rebuild
        logger.info(f"🔄 Admin uploaded Excel dataset ({len(new_items)} items). Rebuilding vector store...")
        rebuild_vectorstore()
        reload_rag_chain()
        
        return {
            "message": f"Berhasil mengunggah {len(new_items)} data tanya-jawab baru dari Excel.",
            "added_count": len(new_items)
        }
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Excel upload error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail=f"Gagal mengunggah file Excel: {str(e)}"
        )

# ─── Admin Dashboard Routes ────────────────────────────────────────────────────
@router.get("/admin/stats", response_model=AdminStatsResponse)
async def get_admin_stats(admin: dict = Depends(get_current_admin)):
    """Fetch analytics for the admin dashboard (Total registered users and total QA documents)."""
    total_users = get_user_count()
    dataset = read_dataset_file()
    return AdminStatsResponse(
        total_users=total_users,
        total_dataset_items=len(dataset),
    )

@router.get("/admin/dataset", response_model=List[DatasetItem])
async def get_admin_dataset(admin: dict = Depends(get_current_admin)):
    """List all entries in the QA dataset."""
    dataset = read_dataset_file()
    items = []
    for item in dataset:
        tags_list = item.get("tags", [])
        if isinstance(tags_list, str):
            tags_list = [t.strip() for t in tags_list.split(",") if t.strip()]
        items.append(
            DatasetItem(
                id=item.get("id"),
                kategori=item.get("kategori", ""),
                pertanyaan=item.get("pertanyaan", ""),
                jawaban=item.get("jawaban", ""),
                tags=tags_list,
            )
        )
    return items

@router.post("/admin/dataset", response_model=DatasetItem)
async def add_dataset_item(
    req: DatasetItem, admin: dict = Depends(get_current_admin)
):
    """Add a new QA entry to the dataset, trigger re-indexing and reload the RAG chain."""
    dataset = read_dataset_file()
    
    # Calculate new ID
    next_id = max([item.get("id", 0) for item in dataset]) + 1 if dataset else 1
    
    new_item = {
        "id": next_id,
        "kategori": req.kategori,
        "pertanyaan": req.pertanyaan,
        "jawaban": req.jawaban,
        "tags": req.tags,
    }
    dataset.append(new_item)
    write_dataset_file(dataset)
    
    # Trigger RAG/Chroma rebuild
    logger.info("🔄 Admin added dataset entry. Rebuilding vector store...")
    rebuild_vectorstore()
    reload_rag_chain()
    
    return DatasetItem(
        id=next_id,
        kategori=new_item["kategori"],
        pertanyaan=new_item["pertanyaan"],
        jawaban=new_item["jawaban"],
        tags=new_item["tags"],
    )

@router.put("/admin/dataset/{item_id}", response_model=DatasetItem)
async def update_dataset_item(
    item_id: int, req: DatasetItem, admin: dict = Depends(get_current_admin)
):
    """Update an existing dataset item and reload the RAG model."""
    dataset = read_dataset_file()
    
    target_idx = -1
    for idx, item in enumerate(dataset):
        if item.get("id") == item_id:
            target_idx = idx
            break
            
    if target_idx == -1:
        raise HTTPException(status_code=404, detail="Item dataset tidak ditemukan.")
        
    updated_item = {
        "id": item_id,
        "kategori": req.kategori,
        "pertanyaan": req.pertanyaan,
        "jawaban": req.jawaban,
        "tags": req.tags,
    }
    
    dataset[target_idx] = updated_item
    write_dataset_file(dataset)
    
    # Trigger RAG/Chroma rebuild
    logger.info(f"🔄 Admin updated dataset entry {item_id}. Rebuilding vector store...")
    rebuild_vectorstore()
    reload_rag_chain()
    
    return DatasetItem(
        id=item_id,
        kategori=updated_item["kategori"],
        pertanyaan=updated_item["pertanyaan"],
        jawaban=updated_item["jawaban"],
        tags=updated_item["tags"],
    )

@router.delete("/admin/dataset/{item_id}")
async def delete_dataset_item(
    item_id: int, admin: dict = Depends(get_current_admin)
):
    """Delete a QA item from the dataset and reload the RAG model."""
    dataset = read_dataset_file()
    
    filtered_dataset = [item for item in dataset if item.get("id") != item_id]
    if len(filtered_dataset) == len(dataset):
        raise HTTPException(status_code=404, detail="Item dataset tidak ditemukan.")
        
    write_dataset_file(filtered_dataset)
    
    # Trigger RAG/Chroma rebuild
    logger.info(f"🔄 Admin deleted dataset entry {item_id}. Rebuilding vector store...")
    rebuild_vectorstore()
    reload_rag_chain()
    
    return {"message": f"Item dataset dengan ID {item_id} berhasil dihapus."}

# ─── Legacy Chat Endpoint & Health check ──────────────────────────────────────
@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """
    Legacy stateless chat endpoint (client-side history).
    Maintains compatibility with any stateless clients.
    """
    try:
        rag = get_rag_chain()
        history = [
            {"role": msg.role, "content": msg.content}
            for msg in (request.chat_history or [])
        ]
        result = rag.chat(
            user_message=request.message,
            chat_history=history,
        )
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
        raise HTTPException(status_code=500, detail="Internal server error.")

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
    """Clear conversation."""
    return {"message": "Chat history cleared."}
