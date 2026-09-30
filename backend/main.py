import logging
import sys
import os

# Add project root to path so 'backend' package is resolvable
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from backend.api.routes import router
from backend.core.config import get_settings
from backend.core.vectorstore import get_or_create_vectorstore
from backend.core.database import init_db

# ─── Logging Setup ────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ─── Startup/Shutdown ─────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Pre-load database and vector store on startup."""
    logger.info("🚀 KUA Chatbot backend starting up...")
    try:
        # Initialize SQLite database
        init_db()
        logger.info("✅ Database ready.")
        
        get_or_create_vectorstore()
        logger.info("✅ Vector store ready.")
    except Exception as e:
        logger.error(f"❌ Failed to initialize on startup: {e}")
    yield
    logger.info("👋 KUA Chatbot backend shutting down.")


# ─── App Factory ──────────────────────────────────────────────────────────────
settings = get_settings()

app = FastAPI(
    title="KUA Chatbot API",
    description="RAG-based Q&A chatbot for KUA (Kantor Urusan Agama) using LangChain + Free LLM",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS - allow React dev server (all localhost/127.0.0.1 ports)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:5175",
        "http://127.0.0.1:3000",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:[0-9]+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(router)


@app.get("/")
async def root():
    return {
        "message": "KUA Chatbot API is running! 🕌",
        "docs": "/docs",
        "health": "/api/v1/health",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
