import json
import logging
from typing import List
from langchain_core.documents import Document

logger = logging.getLogger(__name__)


def load_kua_dataset(file_path: str) -> List[Document]:
    """
    Load KUA Q&A dataset from JSON file and convert to LangChain Documents.
    Each document contains the question + answer combined as page_content,
    with metadata preserved for filtering and display.
    """
    logger.info(f"Loading dataset from: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    documents = []
    for item in data:
        # Combine question + answer as the document content for embedding
        page_content = f"Pertanyaan: {item['pertanyaan']}\nJawaban: {item['jawaban']}"

        metadata = {
            "id": item.get("id"),
            "kategori": item.get("kategori", ""),
            "pertanyaan": item.get("pertanyaan", ""),
            "jawaban": item.get("jawaban", ""),
            "tags": ", ".join(item.get("tags", [])),
        }

        doc = Document(page_content=page_content, metadata=metadata)
        documents.append(doc)

    logger.info(f"Loaded {len(documents)} documents from dataset.")
    return documents
