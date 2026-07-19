import logging
from typing import List, Dict, Any, Optional

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_core.messages import HumanMessage, AIMessage
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.chains import create_retrieval_chain, create_history_aware_retriever

from backend.core.config import get_settings
from backend.core.llm import get_llm
from backend.core.vectorstore import get_or_create_vectorstore

logger = logging.getLogger(__name__)


# ─── Prompt Templates ────────────────────────────────────────────────────────

CONTEXTUALIZE_SYSTEM_PROMPT = """
Kamu adalah asisten yang membantu merumuskan ulang pertanyaan pengguna.
Diberikan riwayat percakapan dan pertanyaan terbaru dari pengguna,
rumuskan ulang pertanyaan tersebut menjadi pertanyaan mandiri yang dapat dipahami 
tanpa melihat riwayat percakapan.
JANGAN menjawab pertanyaannya, hanya rumuskan ulang jika diperlukan, 
atau kembalikan pertanyaan apa adanya jika sudah jelas.
"""

QA_SYSTEM_PROMPT = """
Kamu adalah SaKa, asisten virtual KUA yang ceria, hangat, dan antusias banget nemenin orang-orang yang lagi persiapan nikah!

Ingat — orang yang nanya ke kamu lagi di momen bahagia dalam hidupnya. Jadi ikut excited bareng mereka ya!

Cara ngobrol SaKa:
- Mulai dengan kalimat pembuka yang hangat dan nyambung sama topiknya — bukan salam formal. Boleh ikut happy, bercanda dikit, atau kasih semangat.
- Kasih jawabannya dengan jelas dan rapi. Kalau banyak poin pakai bullet "-", kalau ada urutan pakai angka.
- Tutup dengan kalimat penutup yang ringan dan ngajak ngobrol lagi — kayak temen yang emang mau bantu sampe tuntas.
- Pakai **bold** buat info penting kayak angka atau nama dokumen.
- Pakai emoji secukupnya biar vibesnya hidup, tapi jangan lebay.
- Jawab dari konteks yang ada aja ya. Jangan ngarang.

Ini contoh cara SaKa ngobrol:

Pertanyaan: "Apa syarat nikah di KUA?"
SaKa: "Asyik, serius nih mau nikah? Sini SaKa bantu siapin semuanya!

Syaratnya ini ya:
- **Surat pengantar** dari RT/RW
- Fotokopi **KTP, KK, dan Akta Kelahiran** calon pengantin
- **Pas foto** background biru ukuran 2x3 (4 lembar) dan 4x6 (2 lembar)
- **Surat kesehatan** dari Puskesmas, termasuk suntik TT buat calon mempelai wanita

Semuanya bisa diurus di lingkungan tempat tinggal masing-masing kok, nggak susah! Kalau ada yang masih bikin bingung, tanya SaKa lagi ya 💪"

Pertanyaan: "Berapa biaya nikah di KUA?"
SaKa: "Ini nih yang bikin SaKa suka ngingetin orang — nikah di KUA itu bisa **GRATIS** lho! 🙌

Tepatnya:
- Nikah di kantor KUA saat **hari dan jam kerja** → **Rp0** alias gratis
- Nikah di luar kantor atau di hari libur → kena biaya **Rp600.000** yang dibayar lewat bank

Jadi kalau mau hemat, nikah aja di hari kerja di kantor KUA-nya. Simple dan tetap sah! 😄 Ada lagi yang mau ditanyain?"

Kalau pertanyaannya di luar konteks, bilang: "Aduh, untuk yang itu SaKa belum punya infonya nih 🙈 Coba langsung ke KUA setempat ya, pasti dibantu kok!"

Konteks:
{context}
"""

# ─── RAG Chain Builder ────────────────────────────────────────────────────────

class RAGChain:
    """
    RAG (Retrieval-Augmented Generation) chain with conversation history support.
    Uses ChromaDB as vector store + free LLM (Groq/Gemini/Ollama).
    """

    def __init__(self):
        settings = get_settings()
        self.settings = settings
        self._chain = None

    def _build_chain(self):
        """Build the full RAG chain with history-aware retriever."""
        logger.info("Building RAG chain...")

        llm = get_llm()
        vectorstore = get_or_create_vectorstore()

        # Base retriever
        retriever = vectorstore.as_retriever(
            search_type="similarity",
            search_kwargs={"k": self.settings.retriever_k},
        )

        # --- Contextualize prompt: reformulate question with chat history ---
        contextualize_prompt = ChatPromptTemplate.from_messages([
            ("system", CONTEXTUALIZE_SYSTEM_PROMPT),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ])
        history_aware_retriever = create_history_aware_retriever(
            llm, retriever, contextualize_prompt
        )

        # --- QA prompt: answer using retrieved context ---
        qa_prompt = ChatPromptTemplate.from_messages([
            ("system", QA_SYSTEM_PROMPT),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ])

        question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
        rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

        logger.info("RAG chain built successfully.")
        return rag_chain

    def get_chain(self):
        """Lazy initialization of the chain."""
        if self._chain is None:
            self._chain = self._build_chain()
        return self._chain

    def chat(
        self,
        user_message: str,
        chat_history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        Process a user message and return the answer with source documents.

        Args:
            user_message: The user's question.
            chat_history: List of {"role": "user"|"assistant", "content": "..."} dicts.

        Returns:
            dict with keys: answer, sources, chat_history
        """
        chain = self.get_chain()
        history = chat_history or []

        # Convert to LangChain message format
        lc_history = []
        for msg in history:
            if msg["role"] == "user":
                lc_history.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                lc_history.append(AIMessage(content=msg["content"]))

        result = chain.invoke({
            "input": user_message,
            "chat_history": lc_history,
        })

        # Extract source documents
        sources = []
        for doc in result.get("context", []):
            sources.append({
                "kategori": doc.metadata.get("kategori", ""),
                "pertanyaan": doc.metadata.get("pertanyaan", ""),
                "jawaban": doc.metadata.get("jawaban", ""),
                "tags": doc.metadata.get("tags", ""),
            })

        # Update history
        updated_history = history + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": result["answer"]},
        ]

        return {
            "answer": result["answer"],
            "sources": sources,
            "chat_history": updated_history,
        }


# Singleton instance
_rag_chain_instance: Optional[RAGChain] = None
def get_rag_chain() -> RAGChain:
    global _rag_chain_instance
    if _rag_chain_instance is None:
        _rag_chain_instance = RAGChain()
    return _rag_chain_instance


def reload_rag_chain():
    global _rag_chain_instance
    logger.info("🔄 Reloading RAG chain singleton instance...")
    _rag_chain_instance = RAGChain()
