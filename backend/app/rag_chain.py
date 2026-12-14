import logging
from typing import List, Dict, Any, Optional

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.documents import Document
from langchain.chains.combine_documents import create_stuff_documents_chain

from backend.core.config import get_settings
from backend.core.llm import get_llm
from backend.core.vectorstore import get_or_create_vectorstore
from backend.app.schedule_service import get_schedule_context_for_question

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
- Jika di Konteks terdapat bagian [DATA JADWAL RESMI KUA ...], ikuti aturan ketat ini:
  1. Gunakan angka jumlah jadwal, tanggal, nama hari, dan status (ADA JADWAL, KOSONG, atau TIDAK ADA DATA) PERSIS sesuai data. Jangan pernah mengarang "kuota harian" atau "sisa kuota" karena secara nasional tidak ada batas kuota tetap.
  2. Jika statusnya TIDAK ADA DATA, sampaikan dengan jelas bahwa data untuk tanggal/bulan tersebut belum tersedia di sistem (sertakan cakupan data yang tersedia) dan arahkan menghubungi KUA bersangkutan.
  3. Susun jawaban jadwal dengan sangat rapi agar enak dibaca:
     - Awali dengan 1 kalimat pembuka hangat berisi ringkasan inti (misal total jadwal dan jumlah hari kosong).
     - Pisahkan bagian memakai judul bold di baris sendiri, misalnya **Tanggal yang Ada Jadwal:**, **Tanggal yang Masih Kosong (0 jadwal):** (atau **Tanggal Belum Ada Data:** jika ada).
     - Gunakan bullet `- ` untuk daftar tanggal (contoh: `- **Jumat, 4 September 2026** — 1 jadwal`). Jangan memakai tabel Markdown lebar untuk daftar tanggal.
     - Tutup dengan catatan ringan bahwa untuk kepastian jam akad dan pendaftaran silakan menghubungi KUA bersangkutan.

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
        self._llm = None
        self._contextualize_chain = None
        self._qa_chain = None

    def _ensure_chains(self):
        """Lazily initialize contextualize and QA chains."""
        if self._contextualize_chain is not None and self._qa_chain is not None:
            return

        logger.info("Building Hybrid RAG chains...")
        llm = self._llm or get_llm()
        self._llm = llm

        contextualize_prompt = ChatPromptTemplate.from_messages([
            ("system", CONTEXTUALIZE_SYSTEM_PROMPT),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ])
        self._contextualize_chain = contextualize_prompt | llm | StrOutputParser()

        qa_prompt = ChatPromptTemplate.from_messages([
            ("system", QA_SYSTEM_PROMPT),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ])
        self._qa_chain = create_stuff_documents_chain(llm, qa_prompt)
        logger.info("Hybrid RAG chains built successfully.")

    def chat(
        self,
        user_message: str,
        chat_history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        Process a user message using Hybrid RAG (SQLite schedule context + ChromaDB)
        and return the answer with source documents.
        """
        history = chat_history or []

        # Convert to LangChain message format
        lc_history = []
        for msg in history:
            if msg["role"] == "user":
                lc_history.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                lc_history.append(AIMessage(content=msg["content"]))

        self._ensure_chains()

        # Contextualize follow-up questions only when prior user turns exist
        if any(isinstance(m, HumanMessage) for m in lc_history):
            standalone_question = self._contextualize_chain.invoke({
                "input": user_message,
                "chat_history": lc_history,
            }).strip() or user_message
        else:
            standalone_question = user_message

        # 1. Exact schedule/quota lookup from SQLite if question relates to schedule
        schedule_context = get_schedule_context_for_question(standalone_question)

        # 2. Vector similarity lookup from ChromaDB (when populated)
        vectorstore = get_or_create_vectorstore()
        doc_count = vectorstore._collection.count()
        rag_docs: List[Document] = []
        if doc_count > 0:
            effective_k = max(1, min(self.settings.retriever_k, doc_count))
            retriever = vectorstore.as_retriever(
                search_type="similarity",
                search_kwargs={"k": effective_k},
            )
            rag_docs = retriever.invoke(standalone_question)

        if not rag_docs and not schedule_context:
            empty_answer = (
                "Aduh, basis pengetahuan SaKa saat ini sedang kosong nih 🙈 "
                "Silakan minta admin untuk mengunggah atau menambahkan dataset terlebih dahulu ya!"
            )
            updated_history = history + [
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": empty_answer},
            ]
            return {
                "answer": empty_answer,
                "sources": [],
                "chat_history": updated_history,
            }

        context_docs: List[Document] = []
        if schedule_context:
            context_docs.append(
                Document(
                    page_content=schedule_context,
                    metadata={
                        "kategori": "Jadwal Nikah",
                        "pertanyaan": standalone_question,
                        "jawaban": schedule_context,
                        "tags": "jadwal, tanggal kosong",
                    },
                )
            )
        context_docs.extend(rag_docs)

        answer = self._qa_chain.invoke({
            "context": context_docs,
            "chat_history": lc_history,
            "input": user_message,
        })

        # Extract source documents
        sources = []
        for doc in context_docs:
            sources.append({
                "kategori": doc.metadata.get("kategori", ""),
                "pertanyaan": doc.metadata.get("pertanyaan", ""),
                "jawaban": doc.metadata.get("jawaban", ""),
                "tags": doc.metadata.get("tags", ""),
            })

        # Update history
        updated_history = history + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": answer},
        ]

        return {
            "answer": answer,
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
