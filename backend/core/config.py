from pydantic_settings import BaseSettings
from functools import lru_cache
import os

# Absolute path ke folder backend/ (tempat .env berada)
# Ini memastikan .env selalu ditemukan, tidak peduli dari mana app dijalankan
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.dirname(BACKEND_DIR)
ENV_FILE = os.path.join(BACKEND_DIR, ".env")


class Settings(BaseSettings):
    # LLM Provider
    groq_api_key: str = ""
    llm_model: str = "llama-3.1-8b-instant"   # Updated: llama3-8b-8192 sudah deprecated
    llm_provider: str = "groq"

    # Embedding
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    # Vector Store — path relatif terhadap ROOT project (ChatBot/)
    chroma_persist_dir: str = os.path.join(ROOT_DIR, "data", "vectorstore")

    # Dataset — path relatif terhadap ROOT project (ChatBot/)
    dataset_path: str = os.path.join(ROOT_DIR, "data", "raw", "kua_qa.json")

    # RAG Config
    retriever_k: int = 4
    retriever_score_threshold: float = 0.3

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    class Config:
        env_file = ENV_FILE          # Absolute path ke backend/.env
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
