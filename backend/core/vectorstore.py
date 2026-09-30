import logging
import os
from typing import Optional, List

# Disable ChromaDB telemetry error logs
os.environ["ANONYMIZED_TELEMETRY"] = "False"

import chromadb
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document

from backend.core.config import get_settings
from backend.utils.data_loader import load_kua_dataset

logger = logging.getLogger(__name__)

COLLECTION_NAME = "kua_knowledge_base"

# Global Cache Variables to avoid re-loading model/db on every request
_EMBEDDING_MODEL_CACHE = None
_VECTORSTORE_CACHE = None


def get_embedding_model() -> HuggingFaceEmbeddings:
    """Initialize multilingual embedding model (runs locally, no API key needed)."""
    global _EMBEDDING_MODEL_CACHE
    if _EMBEDDING_MODEL_CACHE is not None:
        return _EMBEDDING_MODEL_CACHE

    settings = get_settings()
    logger.info(f"Loading embedding model: {settings.embedding_model}")

    _EMBEDDING_MODEL_CACHE = HuggingFaceEmbeddings(
        model_name=settings.embedding_model,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
    return _EMBEDDING_MODEL_CACHE


def build_vectorstore(
    documents: List[Document],
    persist_dir: str,
    embeddings: HuggingFaceEmbeddings,
) -> Chroma:
    """Build and persist Chroma vector store from documents."""
    logger.info(f"Building vector store at: {persist_dir}")
    os.makedirs(persist_dir, exist_ok=True)

    vectorstore = Chroma.from_documents(
        documents=documents,
        embedding=embeddings,
        collection_name=COLLECTION_NAME,
        persist_directory=persist_dir,
    )
    logger.info(f"Vector store built with {vectorstore._collection.count()} entries.")
    return vectorstore


def load_vectorstore(
    persist_dir: str,
    embeddings: HuggingFaceEmbeddings,
) -> Optional[Chroma]:
    """Load existing Chroma vector store from disk."""
    if not os.path.exists(persist_dir):
        return None

    try:
        vectorstore = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
            persist_directory=persist_dir,
        )
        count = vectorstore._collection.count()
        if count == 0:
            logger.warning("Vector store exists but is empty.")
            return None
        logger.info(f"Loaded vector store with {count} entries.")
        return vectorstore
    except Exception as e:
        logger.error(f"Failed to load vector store: {e}")
        return None


def get_or_create_vectorstore() -> Chroma:
    """Get existing vector store or build it from the dataset."""
    global _VECTORSTORE_CACHE
    if _VECTORSTORE_CACHE is not None:
        return _VECTORSTORE_CACHE

    settings = get_settings()
    embeddings = get_embedding_model()

    # Try to load existing
    vectorstore = load_vectorstore(settings.chroma_persist_dir, embeddings)

    if vectorstore is None:
        logger.info("No existing vector store found. Building from dataset...")
        documents = load_kua_dataset(settings.dataset_path)
        vectorstore = build_vectorstore(documents, settings.chroma_persist_dir, embeddings)

    _VECTORSTORE_CACHE = vectorstore
    return _VECTORSTORE_CACHE


def rebuild_vectorstore() -> Chroma:
    """Clear all documents in the vector store collection and rebuild from the JSON file."""
    global _VECTORSTORE_CACHE
    # Reset vectorstore cache so it loads the fresh data from dataset
    _VECTORSTORE_CACHE = None

    settings = get_settings()
    embeddings = get_embedding_model()
    logger.info("🔄 Rebuilding vector store. Clearing Chroma collection...")
    
    try:
        # Open collection to delete documents
        vs = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
            persist_directory=settings.chroma_persist_dir,
        )
        existing_ids = vs._collection.get()["ids"]
        if existing_ids:
            logger.info(f"🧹 Clearing {len(existing_ids)} existing documents from collection...")
            vs.delete(ids=existing_ids)
            logger.info("✅ Chroma collection cleared.")
    except Exception as e:
        logger.warning(f"⚠️ Could not clear collection (might not exist yet): {e}")

    # Re-build from the dataset file
    return get_or_create_vectorstore()
