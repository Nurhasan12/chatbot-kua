# 🌸 Avi — Asisten Virtual KUA (Chatbot RAG)

> Chatbot cerdas berbasis **RAG (Retrieval-Augmented Generation)** untuk layanan informasi Kantor Urusan Agama (KUA). Dibangun dengan LangChain, ChromaDB, Groq LLM, dan React.js.

---

## 📋 Daftar Isi

1. [Deskripsi Proyek](#-deskripsi-proyek)
2. [Arsitektur Sistem](#️-arsitektur-sistem)
3. [Struktur Direktori](#-struktur-direktori)
4. [Tech Stack](#-tech-stack)
5. [Alur Sistem — Detail (User Input → Output)](#-alur-sistem--detail-user-input--output)
6. [Panduan Instalasi](#-panduan-instalasi--menjalankan)
7. [Konfigurasi](#️-konfigurasi-environment)
8. [API Reference](#-api-reference)
9. [Kustomisasi](#️-kustomisasi--maintenance)
10. [Troubleshooting](#-troubleshooting-umum)

---

## 📖 Deskripsi Proyek

**Avi** adalah chatbot berbasis AI yang dirancang khusus sebagai asisten virtual KUA (Kantor Urusan Agama). Bot ini menggunakan pendekatan **RAG** agar setiap jawaban selalu berbasis data nyata yang tersimpan di knowledge base — bukan jawaban yang dikarang oleh LLM (_hallucination-free_).

Bot diberi persona bernama **Avi** 🌸: ceria, hangat, antusias, dan informatif — cocok untuk calon pengantin yang sedang mencari informasi pernikahan.

**Cocok untuk:**

- Implementasi layanan _customer service_ otomatis di KUA
- Tugas Akhir / Skripsi bidang NLP, RAG, atau AI Chatbot

---

## 🏗️ Arsitektur Sistem

Aplikasi ini menggunakan arsitektur **client-server** yang terpisah antara frontend dan backend:

```
┌─────────────────────────────────────────────────────────────┐
│                        USER BROWSER                         │
│              React.js + Vite (port :5173)                   │
└───────────────────────────┬─────────────────────────────────┘
                            │ HTTP POST /api/v1/chat
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    BACKEND (FastAPI)                         │
│                     (port :8000)                            │
│                                                             │
│   ┌─────────────┐   ┌──────────────┐   ┌───────────────┐   │
│   │  API Router │──▶│  RAG Chain   │──▶│  Groq LLM     │   │
│   │ (routes.py) │   │(rag_chain.py)│   │(llama-3.1-8b) │   │
│   └─────────────┘   └──────┬───────┘   └───────────────┘   │
│                            │                                │
│                     ┌──────▼───────┐                        │
│                     │  ChromaDB    │                        │
│                     │ (VectorStore)│                        │
│                     └──────┬───────┘                        │
│                            │                                │
│                     ┌──────▼───────┐                        │
│                     │  HuggingFace │                        │
│                     │  Embeddings  │                        │
│                     │  (MiniLM)    │                        │
│                     └─────────────┘                        │
└─────────────────────────────────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│                     DATA LAYER                              │
│   data/raw/kua_qa.json   ──▶   data/vectorstore/ (Chroma)  │
└─────────────────────────────────────────────────────────────┘
```

---

## 📂 Struktur Direktori

```text
avi-cb/
├── backend/
│   ├── api/
│   │   └── routes.py           # FastAPI router: endpoint /chat, /health, /chat/clear
│   ├── app/
│   │   └── rag_chain.py        # 🔥 Inti logika RAG, prompt persona Avi, chain LangChain
│   ├── core/
│   │   ├── config.py           # Settings dari .env (Pydantic BaseSettings)
│   │   ├── llm.py              # Inisialisasi LLM (Groq / Gemini / Ollama)
│   │   └── vectorstore.py      # Build/load ChromaDB + HuggingFace Embeddings
│   ├── models/
│   │   └── schemas.py          # Pydantic schemas: ChatRequest, ChatResponse, dll.
│   ├── utils/
│   │   └── data_loader.py      # Load kua_qa.json → LangChain Documents
│   ├── .env                    # 🔑 API Key & konfigurasi (jangan di-commit!)
│   ├── .env.example            # Template .env
│   ├── main.py                 # Entry point: inisialisasi FastAPI + CORS + lifespan
│   └── requirements.txt        # Dependensi Python
├── frontend/
│   └── src/
│       ├── App.jsx             # Komponen utama UI: chat, typewriter, suggestion chips
│       ├── App.css             # Styling modern chatbot
│       ├── main.jsx            # Entry point React
│       └── index.css           # Global CSS reset
├── data/
│   ├── raw/
│   │   └── kua_qa.json         # 📚 Knowledge Base: dataset Q&A KUA
│   └── vectorstore/            # Database vektor Chroma (di-generate otomatis)
└── README.md
```

---

## 🛠️ Tech Stack

| Lapisan           | Teknologi                               | Keterangan                                                 |
| ----------------- | --------------------------------------- | ---------------------------------------------------------- |
| **Frontend**      | React.js + Vite                         | UI chatbot modern, _typewriter effect_, _suggestion chips_ |
| **Backend**       | FastAPI (Python)                        | REST API, async, auto-docs di `/docs`                      |
| **RAG Framework** | LangChain                               | Orchestration: retriever, chain, prompt, history           |
| **LLM**           | Groq API — `llama-3.1-8b-instant`       | Inference cepat, free tier tersedia                        |
| **Embedding**     | `paraphrase-multilingual-MiniLM-L12-v2` | Lokal via HuggingFace, support Bahasa Indonesia            |
| **Vector DB**     | ChromaDB (lokal)                        | Similarity search, persisted ke disk                       |
| **Data**          | JSON (`kua_qa.json`)                    | Knowledge base Q&A KUA                                     |

---

## 🔄 Alur Sistem — Detail (User Input → Output)

Berikut adalah penjelasan **lengkap dan detail** tentang bagaimana sistem bekerja dari awal hingga akhir — dari user mengetik pertanyaan sampai jawaban muncul di layar.

---

### FASE 0 — Startup Backend (Satu Kali saat Server Pertama Jalan)

Sebelum melayani request apapun, backend melakukan inisialisasi di `main.py` melalui `lifespan()`:

```
python backend/main.py
        │
        ▼
[FastAPI Startup — lifespan()]
        │
        ├─ get_or_create_vectorstore()
        │       │
        │       ├─ [Cek] Apakah folder data/vectorstore/ sudah ada?
        │       │       ├─ YA  → load_vectorstore() → muat dari disk
        │       │       └─ TIDAK → load_kua_dataset() → build_vectorstore()
        │       │                       │
        │       │               [data_loader.py]
        │       │               Baca kua_qa.json
        │       │               Tiap item → LangChain Document:
        │       │                 page_content = "Pertanyaan: ...\nJawaban: ..."
        │       │                 metadata    = {id, kategori, pertanyaan, jawaban, tags}
        │       │                       │
        │       │               [vectorstore.py]
        │       │               Tiap Document di-embed oleh MiniLM
        │       │               Hasil vector disimpan ke ChromaDB (disk)
        │       │
        └─ Vector store siap → Backend online di http://localhost:8000
```

> **Catatan:** Proses embedding hanya terjadi **sekali**. Selanjutnya ChromaDB dibaca dari disk.

---

### FASE 1 — User Mengetik & Mengirim Pesan (Frontend)

**File:** `frontend/src/App.jsx` — fungsi `sendMessage()`

```
User mengetik pertanyaan di <textarea id="chat-input">
        │
        ├─ Tekan Enter (atau klik tombol ➤)
        │
        ▼
[sendMessage() dipanggil]
        │
        ├─ Validasi: input tidak kosong & tidak sedang loading
        ├─ State update: tampilkan pesan user di UI (optimistic update)
        ├─ setIsLoading(true) → tampilkan animasi TypingDots (•••)
        │
        ▼
[HTTP POST → http://localhost:8000/api/v1/chat]
Body JSON:
{
  "message": "Apa syarat nikah di KUA?",
  "chat_history": [
    {"role": "user",      "content": "pesan sebelumnya..."},
    {"role": "assistant", "content": "jawaban sebelumnya..."}
  ]
}
```

> **Chat history** dikirim di setiap request karena backend bersifat **stateless** — tidak menyimpan sesi. Semua konteks percakapan disimpan di state React (`chatHistory`).

---

### FASE 2 — Backend Menerima & Memvalidasi Request

**File:** `backend/api/routes.py` — endpoint `POST /api/v1/chat`

```
[FastAPI menerima request]
        │
        ├─ Validasi otomatis via Pydantic (ChatRequest schema):
        │     - message: str (min_length=1, wajib ada)
        │     - chat_history: List[ChatMessage] (opsional)
        │     - session_id: str (opsional, untuk tracking)
        │
        ├─ Konversi chat_history dari Pydantic → list of dict:
        │     [{"role": "user", "content": "..."}, ...]
        │
        ▼
[Panggil rag.chat(user_message, chat_history)]
```

---

### FASE 3 — RAG Chain Dijalankan (Inti Sistem)

**File:** `backend/app/rag_chain.py` — class `RAGChain`

Chain dibangun **sekali** (lazy init) menggunakan LangChain. Alurnya terdiri dari **dua sub-chain** yang dijalankan secara berurutan:

#### Sub-Chain A: History-Aware Retriever

```
[Input: user_message + chat_history]
        │
        ▼
[Langkah 3.1 — Contextualize Question]
        │
        │  Tujuan: reformulasi pertanyaan ambigu menjadi pertanyaan mandiri
        │  (Mengatasi kasus seperti "Apa syaratnya?" yang tidak jelas syarat apa)
        │
        │  Prompt dikirim ke LLM (Groq):
        │  ┌────────────────────────────────────────────────────┐
        │  │ SYSTEM: "Rumuskan ulang pertanyaan menjadi         │
        │  │          pertanyaan mandiri berdasarkan history..." │
        │  │ HISTORY: [pesan-pesan sebelumnya]                  │
        │  │ HUMAN:   "Apa syaratnya?"                          │
        │  └────────────────────────────────────────────────────┘
        │
        │  LLM Output: "Apa syarat nikah di KUA?" (pertanyaan utuh)
        │
        ▼
[Langkah 3.2 — Embedding Pertanyaan]
        │
        │  Pertanyaan yang sudah dirumuskan ulang dikonversi menjadi
        │  vektor numerik oleh model HuggingFace MiniLM:
        │  "Apa syarat nikah di KUA?" → [0.231, -0.114, 0.847, ...]
        │                                (vektor 384 dimensi)
        │
        ▼
[Langkah 3.3 — Similarity Search di ChromaDB]
        │
        │  Vektor pertanyaan dibandingkan dengan semua vektor dokumen
        │  di ChromaDB menggunakan Cosine Similarity.
        │
        │  Sistem mengambil top-K (default K=4) dokumen paling relevan:
        │  ┌─────────────────────────────────────────────────────────┐
        │  │  Doc 1: "Pertanyaan: Apa syarat nikah... Jawaban: ..."  │
        │  │  Doc 2: "Pertanyaan: Dokumen apa saja... Jawaban: ..."  │
        │  │  Doc 3: "Pertanyaan: Apa saja berkas... Jawaban: ..."   │
        │  │  Doc 4: "Pertanyaan: Syarat administrasi... Jawaban..."  │
        │  └─────────────────────────────────────────────────────────┘
        │
        ▼
[4 Dokumen relevan berhasil di-retrieve]
```

#### Sub-Chain B: Question Answering (Augmented Generation)

```
[Input: 4 dokumen + chat_history + pertanyaan asli user]
        │
        ▼
[Langkah 3.4 — Menyusun Prompt Final ke LLM]
        │
        │  Prompt dirakit oleh create_stuff_documents_chain:
        │  ┌────────────────────────────────────────────────────────┐
        │  │ SYSTEM (QA_SYSTEM_PROMPT):                             │
        │  │   "Kamu adalah Avi 🌸, asisten virtual KUA..."        │
        │  │   "Jawab dari konteks yang ada aja ya. Jangan ngarang."│
        │  │                                                        │
        │  │   Konteks (dari ChromaDB):                            │
        │  │   [Doc1 content] [Doc2 content] [Doc3 content] ...    │
        │  │                                                        │
        │  │ HISTORY: [pesan-pesan sebelumnya]                     │
        │  │                                                        │
        │  │ HUMAN: "Apa syarat nikah di KUA?"                     │
        │  └────────────────────────────────────────────────────────┘
        │
        ▼
[Langkah 3.5 — LLM Generate Jawaban (Groq API)]
        │
        │  Model: llama-3.1-8b-instant
        │  Temperature: 0.2 (jawaban konsisten, tidak terlalu kreatif)
        │  Max tokens: 1024
        │
        │  LLM membaca konteks dari ChromaDB dan menghasilkan
        │  jawaban dengan gaya bahasa persona Avi.
        │
        ▼
[Langkah 3.6 — Ekstraksi Hasil]
        │
        │  result = chain.invoke({...})
        │
        │  Dari result, diambil:
        │  - result["answer"]  → teks jawaban LLM
        │  - result["context"] → list dokumen yang dipakai (untuk sources)
        │
        │  chat_history di-update:
        │  history += [{"role": "user", "content": pertanyaan},
        │               {"role": "assistant", "content": jawaban}]
        │
        ▼
[Return ke routes.py]
{
  "answer": "Asyik, serius nih mau nikah? 🎉 ...",
  "sources": [{kategori, pertanyaan, jawaban, tags}, ...],
  "chat_history": [...]
}
```

---

### FASE 4 — Backend Mengembalikan Response

**File:** `backend/api/routes.py`

```
[Data dari RAGChain]
        │
        ▼
[Serialisasi ke Pydantic ChatResponse]
{
  "answer":       "Asyik, serius nih mau nikah? 🎉 ...",
  "sources":      [{"kategori": "...", "pertanyaan": "...", ...}],
  "chat_history": [{"role": "user", "content": "..."}, ...],
  "session_id":   null
}
        │
        ▼
[HTTP 200 OK → dikirim ke Frontend]
```

---

### FASE 5 — Frontend Menerima & Menampilkan Jawaban

**File:** `frontend/src/App.jsx`

```
[Response JSON diterima]
        │
        ├─ data.answer → dibungkus sebagai botMsg
        ├─ data.chat_history → disimpan ke state chatHistory
        │   (akan dikirim lagi di request berikutnya)
        │
        ▼
[setMessages → tambah botMsg ke daftar pesan]
[setTypingIdx → tandai index pesan bot untuk efek typewriter]
        │
        ▼
[Komponen <Message> dirender]
        │
        ├─ [useTypewriter Hook]
        │     Teks jawaban diungkap kata per kata setiap 30ms
        │     "Asyik," → "Asyik, serius" → "Asyik, serius nih" → ...
        │
        ├─ [renderText()]
        │     Parse teks LLM → elemen HTML terstruktur:
        │     - **bold** → <strong>
        │     - "- item" → <ul><li>
        │     - "1. item" → <ol><li>
        │     - "> quote" → <div class="msg-quote">
        │     - **Heading:** → <p class="msg-heading">
        │     - Filler phrases (salam, terima kasih) → dihapus otomatis
        │
        ▼
[Jawaban muncul di UI dengan efek mengetik]
[isLoading = false → animasi TypingDots hilang]
[inputRef.focus() → kursor kembali ke kotak input]
```

---

### Ringkasan Alur (Diagram Sederhana)

```
USER                    FRONTEND                 BACKEND                   EXTERNAL
 │                         │                        │                         │
 │── ketik pertanyaan ────▶│                        │                         │
 │── tekan Enter ─────────▶│                        │                         │
 │                         │── POST /api/v1/chat ──▶│                         │
 │                         │   {message, history}   │                         │
 │                         │                        │── contextualize ────────▶│ Groq LLM
 │                         │                        │◀─ pertanyaan utuh ───────│
 │                         │                        │                         │
 │                         │                        │── embed pertanyaan      │
 │                         │                        │   (MiniLM, lokal)       │
 │                         │                        │                         │
 │                         │                        │── similarity search     │
 │                         │                        │   (ChromaDB, lokal)     │
 │                         │                        │   top-4 dokumen         │
 │                         │                        │                         │
 │                         │                        │── generate jawaban ─────▶│ Groq LLM
 │                         │                        │◀─ teks jawaban Avi ──────│
 │                         │                        │                         │
 │                         │◀─ 200 OK {answer,...} ─│                         │
 │                         │                        │                         │
 │                         │ typewriter effect       │                         │
 │◀── jawaban muncul ──────│ (30ms/kata)             │                         │
```

---

## 🚀 Panduan Instalasi & Menjalankan

### Persyaratan Sistem

| Kebutuhan | Versi Minimal                              |
| --------- | ------------------------------------------ |
| Python    | 3.9+                                       |
| Node.js   | 18+                                        |
| RAM       | 2 GB (untuk embedding model MiniLM)        |
| Internet  | Diperlukan untuk download model & Groq API |

---

### 1. Clone & Persiapan

```bash
git clone <url-repo-ini>
cd avi-cb
```

---

### 2. Setup Backend

```bash
# Buat virtual environment
python -m venv venv_kua
source venv_kua/bin/activate      # Mac/Linux
# venv_kua\Scripts\activate       # Windows

# Install dependensi Python
pip install -r backend/requirements.txt
```

---

### 3. Konfigurasi Environment

Buat file `backend/.env` (atau copy dari `backend/.env.example`):

```env
# --- LLM Provider ---
GROQ_API_KEY=masukkan_api_key_groq_anda

# --- Model ---
LLM_MODEL=llama-3.1-8b-instant
LLM_PROVIDER=groq

# --- Embedding (lokal, tidak perlu API key) ---
EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

> 🔑 Dapatkan API key **gratis** di [console.groq.com](https://console.groq.com/keys)

---

### 4. Jalankan Backend

> **Penting:** Harus dijalankan dari **folder root** (`avi-cb/`), bukan dari dalam `backend/`.

```bash
python backend/main.py
```

Output saat berhasil:

```
2026-05-14 10:00:00 [INFO] KUA Chatbot backend starting up...
2026-05-14 10:00:05 [INFO] Loaded vector store with 120 entries.
2026-05-14 10:00:05 [INFO] Vector store ready.
INFO:     Uvicorn running on http://0.0.0.0:8000
```

Backend tersedia di: `http://localhost:8000`  
Dokumentasi API otomatis: `http://localhost:8000/docs`

---

### 5. Setup & Jalankan Frontend

Buka terminal **baru**:

```bash
cd frontend
npm install
npm run dev
```

Frontend tersedia di: `http://localhost:5173`

---

## ⚙️ Konfigurasi Environment

Semua konfigurasi dikelola via `backend/core/config.py` menggunakan Pydantic BaseSettings. Nilai default bisa di-override lewat `backend/.env`:

| Variable          | Default                                 | Keterangan                                |
| ----------------- | --------------------------------------- | ----------------------------------------- |
| `GROQ_API_KEY`    | `""`                                    | API key Groq (wajib)                      |
| `LLM_MODEL`       | `llama-3.1-8b-instant`                  | Model LLM yang digunakan                  |
| `LLM_PROVIDER`    | `groq`                                  | Provider: `groq`, `gemini`, `ollama`      |
| `EMBEDDING_MODEL` | `paraphrase-multilingual-MiniLM-L12-v2` | Model embedding HuggingFace               |
| `RETRIEVER_K`     | `4`                                     | Jumlah dokumen yang di-retrieve per query |
| `HOST`            | `0.0.0.0`                               | Host server backend                       |
| `PORT`            | `8000`                                  | Port server backend                       |

---

## 📡 API Reference

### `POST /api/v1/chat`

Endpoint utama untuk mengirim pesan ke chatbot.

**Request Body:**

```json
{
  "message": "Apa syarat nikah di KUA?",
  "chat_history": [
    { "role": "user", "content": "Halo" },
    { "role": "assistant", "content": "Halo! Ada yang bisa Avi bantu?" }
  ],
  "session_id": "optional-string"
}
```

**Response:**

```json
{
  "answer": "Asyik, serius nih mau nikah? 🎉 ...",
  "sources": [
    {
      "kategori": "Persyaratan",
      "pertanyaan": "Apa syarat nikah di KUA?",
      "jawaban": "Syaratnya adalah...",
      "tags": "syarat, nikah, dokumen"
    }
  ],
  "chat_history": [...],
  "session_id": null
}
```

---

### `GET /api/v1/health`

Cek status backend, LLM, dan vector store.

**Response:**

```json
{
  "status": "ok",
  "llm_provider": "groq",
  "llm_model": "llama-3.1-8b-instant",
  "vectorstore_ready": true,
  "total_documents": 120
}
```

---

### `DELETE /api/v1/chat/clear`

Reset session (informasi saja, history disimpan di sisi client).

---

## 🛠️ Kustomisasi & Maintenance

### Mengubah Persona / Gaya Bahasa Bot

Edit file `backend/app/rag_chain.py`, cari variabel `QA_SYSTEM_PROMPT`. Di sana bisa diubah:

- Nama bot
- Gaya bahasa (formal/santai)
- Aturan formatting jawaban
- Instruksi tambahan

### Menambah/Mengubah Knowledge Base

1. Buka `data/raw/kua_qa.json`
2. Tambahkan item baru dengan format:
   ```json
   {
     "id": 101,
     "kategori": "Persyaratan",
     "pertanyaan": "Apa itu buku nikah?",
     "jawaban": "Buku nikah adalah dokumen resmi...",
     "tags": ["buku nikah", "dokumen"]
   }
   ```
3. **Hapus folder** `data/vectorstore/` agar vector store di-rebuild
4. Restart backend

### Mengganti LLM Provider

Edit `backend/.env`:

```env
# Gunakan Google Gemini (gratis via AI Studio)
LLM_PROVIDER=gemini
LLM_MODEL=gemini-1.5-flash
GOOGLE_API_KEY=...

# Atau Ollama (100% lokal, tidak perlu API key)
LLM_PROVIDER=ollama
LLM_MODEL=llama3
```

### Mengubah Tampilan UI

- Layout & logika: `frontend/src/App.jsx`
- Warna, animasi, bubble chat: `frontend/src/App.css`

---

## 🐛 Troubleshooting Umum

| Masalah                                          | Penyebab                                    | Solusi                                                                           |
| ------------------------------------------------ | ------------------------------------------- | -------------------------------------------------------------------------------- |
| `ModuleNotFoundError: No module named 'backend'` | Dijalankan dari folder yang salah           | Jalankan dari root: `python backend/main.py`                                     |
| `Internal Server Error (500)`                    | GROQ_API_KEY salah atau model deprecated    | Cek API key di `backend/.env`, pastikan model `llama-3.1-8b-instant` masih aktif |
| Bot menjawab "Avi belum punya infonya"           | Pertanyaan di luar konteks dataset          | Tambahkan data di `kua_qa.json`, rebuild vectorstore                             |
| Frontend tidak bisa konek ke backend             | CORS / backend belum jalan                  | Pastikan backend berjalan di port 8000 sebelum membuka frontend                  |
| Embedding model lama download                    | Download model MiniLM pertama kali (~120MB) | Tunggu, proses ini hanya terjadi sekali                                          |
| Vector store kosong saat startup                 | Folder `vectorstore/` ada tapi kosong       | Hapus folder `data/vectorstore/` lalu restart backend                            |

---

## 📄 Lisensi

Proyek ini dibuat untuk keperluan akademis (Tugas Akhir). Bebas digunakan dan dimodifikasi dengan menyertakan kredit.

---

_Dibuat dengan 💚 untuk memudahkan akses informasi KUA bagi masyarakat._
