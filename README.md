# 🌸 Avi - Asisten Virtual KUA (Chatbot RAG)

Proyek ini adalah sistem **Chatbot cerdas** berbasis RAG (Retrieval-Augmented Generation) yang dirancang khusus untuk menjadi Asisten Virtual Kantor Urusan Agama (KUA). Bot ini diberi persona bernama **Avi**, yang memiliki gaya bahasa ramah, santai, namun informatif.

Sistem ini sangat cocok untuk diimplementasikan sebagai layanan *customer service* otomatis atau bahan Tugas Akhir (TA) terkait penerapan NLP dan RAG.

---

## 🏗️ Arsitektur Sistem

Aplikasi ini menggunakan arsitektur modern yang memisahkan antara frontend dan backend:

1. **Frontend (User Interface):**
   - **Framework:** React.js + Vite
   - **Fitur Utama:** Desain modern, efek *typewriter* (animasi teks mengetik), integrasi API asinkron, dan tampilan *responsive*.
2. **Backend (API & AI Logic):**
   - **Framework:** FastAPI (Python)
   - **AI/LLM Engine:** LangChain
   - **LLM Provider:** Groq API (`llama-3.1-8b-instant`) - Dipilih karena sangat cepat dan memiliki *free tier* yang memadai.
   - **Vector Database:** ChromaDB (Lokal)
   - **Embedding Model:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (Lokal via HuggingFace, gratis dan sangat baik untuk Bahasa Indonesia).
3. **Data Source (Knowledge Base):**
   - File JSON (`data/raw/kua_qa.json`) yang berisi kumpulan tanya jawab seputar aturan dan administrasi KUA.

---

## 📂 Struktur Direktori

```text
ChatBot/
├── backend/                  # Kode sumber Backend (Python)
│   ├── api/                  # Routing API (FastAPI endpoints)
│   ├── app/                  # Logika utama aplikasi
│   │   └── rag_chain.py      # 🔥 Inti logika RAG & Prompt LLM (Persona Avi)
│   ├── core/                 # Konfigurasi inti (Settings, LLM init, Vectorstore init)
│   ├── models/               # Skema data (Pydantic models)
│   ├── utils/                # Script utilitas (Loader dataset)
│   ├── .env                  # File konfigurasi (API Key Groq)
│   ├── main.py               # Entry point untuk menjalankan server backend
│   └── requirements.txt      # Daftar dependensi Python
├── frontend/                 # Kode sumber Frontend (React + Vite)
│   ├── src/
│   │   ├── App.jsx           # Komponen utama UI Chatbot
│   │   ├── App.css           # Styling tampilan chatbot modern
│   │   └── main.jsx          # Entry point React
│   └── package.json          # Daftar dependensi Node.js
├── data/
│   ├── raw/                  # Dataset mentah (.json)
│   │   └── kua_qa.json       # Knowledge base KUA
│   └── vectorstore/          # Database vektor Chroma (Digenerate otomatis)
└── README.md                 # Dokumentasi ini
```

---

## 🚀 Panduan Instalasi & Menjalankan

### Persyaratan Sistem
- Python 3.9+
- Node.js 18+

### 1. Setup Backend
Buka terminal dan arahkan ke direktori root proyek (`ChatBot/`).

```bash
# 1. Buat virtual environment (opsional tapi disarankan)
python -m venv venv_kua
source venv_kua/bin/activate  # Untuk Mac/Linux
# venv_kua\Scripts\activate   # Untuk Windows

# 2. Masuk ke folder backend dan install dependensi
cd backend
pip install -r requirements.txt

# 3. Setup Environment Variables
# Copy file .env.example (jika ada) atau buat file .env di dalam folder backend/
# Isi dengan konfigurasi berikut:
```

**Isi `backend/.env`:**
```env
# --- LLM Provider: Groq ---
GROQ_API_KEY=masukkan_api_key_groq_anda_di_sini

# --- LLM Model ---
LLM_MODEL=llama-3.1-8b-instant
LLM_PROVIDER=groq

# --- Embedding & Path ---
EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```
*(Dapatkan API key gratis di [console.groq.com](https://console.groq.com))*

**Menjalankan Backend:**
Harus dijalankan dari folder **root** (folder `ChatBot`):
```bash
python backend/main.py
```
*Backend akan berjalan di `http://localhost:8000`*

---

### 2. Setup Frontend
Buka terminal baru.

```bash
# 1. Masuk ke folder frontend
cd frontend

# 2. Install library
npm install

# 3. Jalankan server development
npm run dev
```
*Frontend akan berjalan biasanya di `http://localhost:5173`*

---

## ⚙️ Alur Kerja Sistem RAG (Cara Kerja Bot)

Untuk kebutuhan penjelasan Tugas Akhir, berikut adalah *flow* bagaimana bot menjawab pertanyaan:

1. **User Input:** Pengguna mengirimkan pesan melalui UI React.
2. **Contextualize Question:** LangChain akan melihat *history* percakapan sebelumnya. Jika pertanyaan berupa kata ganti (contoh: "Syaratnya apa?"), LangChain akan merumuskan ulang pertanyaan menjadi utuh ("Apa syarat nikah di KUA?").
3. **Retrieval (Pencarian):** Pertanyaan diubah menjadi *vector embedding* menggunakan model `MiniLM`. Sistem kemudian mencari dokumen/jawaban yang paling mirip (Similarity Search) di dalam database ChromaDB.
4. **Augmented Generation:** Dokumen yang ditemukan digabungkan dengan *System Prompt* (Persona Avi) dan pertanyaan *user*, lalu dikirim ke LLM (Groq Llama 3).
5. **Streaming/Formatting Response:** LLM membalas berdasarkan dokumen tersebut dengan gaya bahasa santai. Frontend menerima teks tersebut dan memunculkannya perlahan menggunakan efek *typewriter*.

---

## 🛠️ Kustomisasi & Perbaikan (Maintenance)

Jika sistem diserahkan ke orang lain, berikut adalah panduan modifikasinya:

### Mengubah Gaya Bahasa / Persona Bot
Buka file `backend/app/rag_chain.py`. Cari variabel `QA_SYSTEM_PROMPT`. Anda bisa mengubah instruksi di sana (misal: menjadikannya lebih formal, mengganti nama bot, atau mengubah aturan *formatting*).

### Menambah/Mengubah Pengetahuan Bot (Dataset)
1. Buka file `data/raw/kua_qa.json`.
2. Tambahkan pasang `"pertanyaan"` dan `"jawaban"` baru dengan format JSON yang sama.
3. **PENTING:** Setelah mengubah dataset, hapus folder `data/vectorstore` agar sistem membuat ulang database *vector* saat backend dijalankan kembali.

### Mengubah Tampilan Chatbot (UI/UX)
- Struktur layout dan logika chat ada di `frontend/src/App.jsx`.
- Warna, *bubble chat*, animasi pengetikan, dll ada di `frontend/src/App.css`.

---

## 🐛 Troubleshooting Umum

- **Pesan error `ModuleNotFoundError: No module named ...` saat jalankan backend:** Pastikan Anda menjalankan `python backend/main.py` dari direktori root `ChatBot/`, bukan dari dalam folder `backend/`.
- **Bot tidak mau menjawab (Internal Server Error):** Cek API Key Groq di `backend/.env`. Pastikan model yang digunakan masih aktif (saat ini `llama-3.1-8b-instant`).
- **Bot menjawab "Maaf saya belum punya infonya":** Artinya pertanyaan tidak ada atau tidak relevan dengan dataset `kua_qa.json`. Ini adalah perilaku yang **diharapkan** agar bot tidak *hallucination* (mengarang jawaban).
