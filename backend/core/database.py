import sqlite3
import os
import calendar
import hashlib
import uuid
import json
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional, Tuple

from backend.core.config import get_settings

logger = logging.getLogger(__name__)

# Resolve the DB Path relative to the ROOT directory
settings = get_settings()
# settings.chroma_persist_dir is usually data/vectorstore, so we place DB in data/
DB_DIR = os.path.dirname(settings.chroma_persist_dir)
DB_PATH = os.path.join(DB_DIR, "chatbot.db")

def get_db_connection():
    """Create a thread-safe connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # Enable foreign keys
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

# ─── Password Hashing Helpers ──────────────────────────────────────────────────
def hash_password(password: str) -> str:
    """Hash password using PBKDF2 HMAC SHA-256 with a unique salt."""
    salt = os.urandom(16)
    pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
    return salt.hex() + ":" + pwd_hash.hex()

def verify_password(password: str, hashed_password: str) -> bool:
    """Verify a password against its stored hash."""
    try:
        salt_hex, hash_hex = hashed_password.split(":")
        salt = bytes.fromhex(salt_hex)
        expected_hash = bytes.fromhex(hash_hex)
        pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
        return pwd_hash == expected_hash
    except Exception:
        return False

# ─── Database Initialization ───────────────────────────────────────────────────
def init_db():
    """Initialize the SQLite tables and seed the default admin account."""
    logger.info(f"💾 Initializing SQLite database at: {DB_PATH}")
    os.makedirs(DB_DIR, exist_ok=True)
    
    with get_db_connection() as conn:
        # 1. Users table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # 2. User sessions table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );
        """)
        
        # 3. Chat sessions table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_sessions (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );
        """)
        
        # 4. Chat messages table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                sources TEXT, -- JSON serialized list of source docs
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );
        """)
        
        # Indexes for fast querying
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON chat_sessions(user_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON chat_messages(session_id);")

        # 5. Marriage schedule calendar (exact 3-state daily tracking: ADA JADWAL | KOSONG | TIDAK ADA DATA)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schedule_calendar (
                tanggal TEXT PRIMARY KEY,
                hari TEXT NOT NULL,
                kategori_hari TEXT NOT NULL,
                jumlah_jadwal INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL,
                keterangan TEXT DEFAULT '',
                source_file TEXT DEFAULT '',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # Seed admin user if no users exist
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM users")
        if cursor.fetchone()["count"] == 0:
            logger.info("👥 No users found. Seeding default admin account...")
            admin_pwd_hash = hash_password("admin123")
            conn.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                ("admin", admin_pwd_hash, "admin")
            )
            conn.commit()
            logger.info("✅ Admin account created: admin / admin123")

# ─── Auth Operations ───────────────────────────────────────────────────────────
def register_user(username: str, password: str, role: str = "user") -> Optional[int]:
    """Register a new user. Returns the user's ID or None if username is taken."""
    hashed_pwd = hash_password(password)
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (username, hashed_pwd, role)
            )
            conn.commit()
            return cursor.lastrowid
    except sqlite3.IntegrityError:
        # Username already exists
        return None

def authenticate_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    """Authenticate user. Returns user info dict if valid, else None."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        
        if user and verify_password(password, user["password_hash"]):
            return {
                "id": user["id"],
                "username": user["username"],
                "role": user["role"]
            }
    return None

def create_session(user_id: int) -> str:
    """Create a new session token for the user."""
    token = secrets_token()
    with get_db_connection() as conn:
        conn.execute(
            "INSERT INTO user_sessions (token, user_id) VALUES (?, ?)",
            (token, user_id)
        )
        conn.commit()
    return token

def secrets_token() -> str:
    return uuid.uuid4().hex + uuid.uuid4().hex

def verify_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify session token. Returns user info if valid, else None."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT u.id, u.username, u.role 
            FROM user_sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token = ?
        """, (token,))
        user = cursor.fetchone()
        if user:
            return {
                "id": user["id"],
                "username": user["username"],
                "role": user["role"]
            }
    return None

def delete_session(token: str):
    """Delete a session token on logout."""
    with get_db_connection() as conn:
        conn.execute("DELETE FROM user_sessions WHERE token = ?", (token,))
        conn.commit()

# ─── Admin Statistics ──────────────────────────────────────────────────────────
def get_user_count() -> int:
    """Get the total count of registered users."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM users")
        return cursor.fetchone()["count"]

# ─── Chat Session Operations ──────────────────────────────────────────────────
def create_chat_session(user_id: int, title: str = "Percakapan Baru") -> Dict[str, Any]:
    """Create a new chat session."""
    session_id = uuid.uuid4().hex
    with get_db_connection() as conn:
        conn.execute(
            "INSERT INTO chat_sessions (id, user_id, title) VALUES (?, ?, ?)",
            (session_id, user_id, title)
        )
        conn.commit()
    return {"id": session_id, "title": title}

def get_chat_sessions(user_id: int) -> List[Dict[str, Any]]:
    """List all chat sessions for a user, sorted by creation date."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, title, created_at FROM chat_sessions WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,)
        )
        return [dict(row) for row in cursor.fetchall()]

def get_chat_session(session_id: str) -> Optional[Dict[str, Any]]:
    """Get details of a single chat session."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM chat_sessions WHERE id = ?", (session_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def update_chat_session_title(session_id: str, user_id: int, title: str) -> bool:
    """Update title of a chat session."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE chat_sessions SET title = ? WHERE id = ? AND user_id = ?",
            (title, session_id, user_id)
        )
        conn.commit()
        return cursor.rowcount > 0

def delete_chat_session(session_id: str, user_id: int) -> bool:
    """Delete a chat session if it belongs to the user."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM chat_sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id)
        )
        conn.commit()
        return cursor.rowcount > 0

# ─── Chat Message Operations ───────────────────────────────────────────────────
def add_chat_message(session_id: str, role: str, content: str, sources: Optional[List[Dict[str, Any]]] = None) -> int:
    """Save a chat message in the database."""
    sources_json = json.dumps(sources) if sources else None
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO chat_messages (session_id, role, content, sources) VALUES (?, ?, ?, ?)",
            (session_id, role, content, sources_json)
        )
        conn.commit()
        return cursor.lastrowid

def get_chat_messages(session_id: str) -> List[Dict[str, Any]]:
    """Retrieve all messages for a session, ordered by time."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT role, content, sources, created_at FROM chat_messages WHERE session_id = ? ORDER BY id ASC",
            (session_id,)
        )
        messages = []
        for row in cursor.fetchall():
            msg = {
                "role": row["role"],
                "content": row["content"],
                "created_at": row["created_at"]
            }
            if row["sources"]:
                try:
                    msg["sources"] = json.loads(row["sources"])
                except Exception:
                    msg["sources"] = []
            else:
                msg["sources"] = []
            messages.append(msg)
        return messages


# ─── Marriage Schedule Calendar Operations ────────────────────────────────────
HARI_ID = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
BULAN_ID = (
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)


def _day_meta(d: date) -> Tuple[str, str]:
    """Return Indonesian weekday name and category ('Hari Kerja' | 'Akhir Pekan')."""
    return HARI_ID[d.weekday()], ("Akhir Pekan" if d.weekday() >= 5 else "Hari Kerja")


def _normalize_calendar_status(jumlah_jadwal: int, status: str) -> Tuple[int, str]:
    """Enforce consistent (jumlah_jadwal, status) across the 3 allowed states."""
    upper = (status or "").strip().upper()
    if "TIDAK ADA" in upper or "BELUM" in upper:
        return 0, "TIDAK ADA DATA"
    if jumlah_jadwal > 0:
        return jumlah_jadwal, "ADA JADWAL"
    if "ADA" in upper and "TIDAK" not in upper:
        return max(1, jumlah_jadwal), "ADA JADWAL"
    return 0, "KOSONG"


def _synthetic_no_data_day(d: date) -> Dict[str, Any]:
    """Return synthetic TIDAK ADA DATA entry for dates absent from schedule_calendar."""
    hari, kategori_hari = _day_meta(d)
    return {
        "tanggal": d.isoformat(),
        "hari": hari,
        "kategori_hari": kategori_hari,
        "jumlah_jadwal": 0,
        "status": "TIDAK ADA DATA",
        "keterangan": "Data belum tersedia — hubungi KUA",
    }


def _row_to_calendar_day(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "tanggal": row["tanggal"],
        "hari": row["hari"],
        "kategori_hari": row["kategori_hari"],
        "jumlah_jadwal": int(row["jumlah_jadwal"]),
        "status": row["status"],
        "keterangan": row["keterangan"] or "",
    }


def has_schedule_calendar_data() -> bool:
    """Return True if at least one row exists in schedule_calendar."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT EXISTS(SELECT 1 FROM schedule_calendar) AS has_data")
        return bool(cursor.fetchone()["has_data"])


def get_total_schedule_count() -> int:
    """Get total scheduled marriages across all ADA JADWAL days."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COALESCE(SUM(jumlah_jadwal), 0) AS total FROM schedule_calendar WHERE status = 'ADA JADWAL'"
        )
        return int(cursor.fetchone()["total"])


def get_schedule_coverage() -> Optional[Dict[str, Any]]:
    """Get overall date coverage (min/max date with known data) and summary counts."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                MIN(CASE WHEN status != 'TIDAK ADA DATA' THEN tanggal END) AS min_date,
                MAX(CASE WHEN status != 'TIDAK ADA DATA' THEN tanggal END) AS max_date,
                COALESCE(SUM(CASE WHEN status = 'ADA JADWAL' THEN jumlah_jadwal ELSE 0 END), 0) AS total_jadwal,
                SUM(CASE WHEN status = 'ADA JADWAL' THEN 1 ELSE 0 END) AS days_with_schedule,
                SUM(CASE WHEN status = 'KOSONG' THEN 1 ELSE 0 END) AS days_empty,
                SUM(CASE WHEN status = 'TIDAK ADA DATA' THEN 1 ELSE 0 END) AS days_no_data,
                COUNT(*) AS total_rows
            FROM schedule_calendar
            """
        )
        row = cursor.fetchone()
        if not row or not row["total_rows"]:
            return None
        return {
            "min_date": row["min_date"],
            "max_date": row["max_date"],
            "total_jadwal": int(row["total_jadwal"] or 0),
            "days_with_schedule": int(row["days_with_schedule"] or 0),
            "days_empty": int(row["days_empty"] or 0),
            "days_no_data": int(row["days_no_data"] or 0),
        }


def upsert_schedule_calendar_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Insert or update daily schedule calendar rows in SQLite."""
    if not rows:
        return {
            "upserted_count": 0,
            "total_schedules": 0,
            "months_breakdown": {},
        }

    total_schedules = 0
    months_breakdown: Dict[str, int] = {}

    with get_db_connection() as conn:
        cursor = conn.cursor()
        for item in rows:
            d = date.fromisoformat(item["tanggal"])
            default_hari, default_kat = _day_meta(d)
            hari = (item.get("hari") or "").strip() or default_hari
            kategori_hari = (item.get("kategori_hari") or "").strip() or default_kat
            jml, status = _normalize_calendar_status(
                int(item.get("jumlah_jadwal") or 0), item.get("status", "")
            )
            keterangan = (item.get("keterangan") or "").strip()
            source_file = (item.get("source_file") or "").strip()

            cursor.execute(
                """
                INSERT INTO schedule_calendar (
                    tanggal, hari, kategori_hari, jumlah_jadwal, status, keterangan, source_file, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(tanggal) DO UPDATE SET
                    hari = excluded.hari,
                    kategori_hari = excluded.kategori_hari,
                    jumlah_jadwal = excluded.jumlah_jadwal,
                    status = excluded.status,
                    keterangan = excluded.keterangan,
                    source_file = excluded.source_file,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (item["tanggal"], hari, kategori_hari, jml, status, keterangan, source_file),
            )
            total_schedules += jml
            month_key = item["tanggal"][:7]
            months_breakdown[month_key] = months_breakdown.get(month_key, 0) + jml
        conn.commit()

    return {
        "upserted_count": len(rows),
        "total_schedules": total_schedules,
        "months_breakdown": months_breakdown,
    }


def upsert_single_schedule_day(
    tanggal: str, jumlah_jadwal: int, status: str, keterangan: str = ""
) -> Dict[str, Any]:
    """Update a single calendar date's schedule count/status and return the saved entry."""
    d = date.fromisoformat(tanggal)
    hari, kategori_hari = _day_meta(d)
    jml, norm_status = _normalize_calendar_status(jumlah_jadwal, status)
    clean_note = (keterangan or "").strip()
    if not clean_note:
        if norm_status == "ADA JADWAL":
            clean_note = "Ada jadwal tercatat"
        elif norm_status == "KOSONG":
            clean_note = "0 jadwal tercatat — konfirmasi KUA"
        else:
            clean_note = "Data belum tersedia — hubungi KUA"

    upsert_schedule_calendar_rows([
        {
            "tanggal": d.isoformat(),
            "hari": hari,
            "kategori_hari": kategori_hari,
            "jumlah_jadwal": jml,
            "status": norm_status,
            "keterangan": clean_note,
            "source_file": "manual_edit",
        }
    ])
    return get_date_schedule_detail(d.isoformat())


def get_available_schedule_months() -> List[Dict[str, Any]]:
    """Return distinct YYYY-MM months stored in schedule_calendar with summary counts."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                substr(tanggal, 1, 7) AS month,
                COALESCE(SUM(CASE WHEN status = 'ADA JADWAL' THEN jumlah_jadwal ELSE 0 END), 0) AS total_jadwal,
                SUM(CASE WHEN status = 'ADA JADWAL' THEN 1 ELSE 0 END) AS days_with_schedule,
                SUM(CASE WHEN status = 'KOSONG' THEN 1 ELSE 0 END) AS days_empty,
                SUM(CASE WHEN status = 'TIDAK ADA DATA' THEN 1 ELSE 0 END) AS days_no_data
            FROM schedule_calendar
            GROUP BY substr(tanggal, 1, 7)
            ORDER BY month DESC
            """
        )
        months = []
        for row in cursor.fetchall():
            month_str = row["month"]
            try:
                year_val, month_val = map(int, month_str.split("-"))
                label = f"{BULAN_ID[month_val]} {year_val}"
            except Exception:
                label = month_str
            months.append({
                "month": month_str,
                "label": label,
                "total_jadwal": int(row["total_jadwal"] or 0),
                "days_with_schedule": int(row["days_with_schedule"] or 0),
                "days_empty": int(row["days_empty"] or 0),
                "days_no_data": int(row["days_no_data"] or 0),
            })
        return months


def _summarize_days_list(days: List[Dict[str, Any]]) -> Dict[str, Any]:
    total_jadwal = 0
    days_with_schedule = 0
    days_empty = 0
    days_no_data = 0
    busiest_day: Optional[Dict[str, Any]] = None

    for entry in days:
        if entry["status"] == "ADA JADWAL":
            days_with_schedule += 1
            total_jadwal += entry["jumlah_jadwal"]
            if busiest_day is None or entry["jumlah_jadwal"] > busiest_day["jumlah_jadwal"]:
                busiest_day = {
                    "tanggal": entry["tanggal"],
                    "hari": entry["hari"],
                    "jumlah_jadwal": entry["jumlah_jadwal"],
                }
        elif entry["status"] == "KOSONG":
            days_empty += 1
        else:
            days_no_data += 1

    return {
        "has_any_data": (days_with_schedule + days_empty) > 0,
        "total_jadwal": total_jadwal,
        "days_with_schedule": days_with_schedule,
        "days_empty": days_empty,
        "days_no_data": days_no_data,
        "busiest_day": busiest_day,
    }


def get_month_schedule_details(year: int, month: int) -> Dict[str, Any]:
    """Compute day-by-day 3-state schedule calendar details for a given YYYY-MM month."""
    month_prefix = f"{year:04d}-{month:02d}"
    _, num_days = calendar.monthrange(year, month)

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT tanggal, hari, kategori_hari, jumlah_jadwal, status, keterangan
            FROM schedule_calendar
            WHERE tanggal LIKE ?
            """,
            (f"{month_prefix}-%",),
        )
        rows_by_date = {row["tanggal"]: _row_to_calendar_day(row) for row in cursor.fetchall()}

    days: List[Dict[str, Any]] = []
    for day_num in range(1, num_days + 1):
        d = date(year, month, day_num)
        iso = d.isoformat()
        days.append(rows_by_date.get(iso) or _synthetic_no_data_day(d))

    summary = _summarize_days_list(days)
    return {
        "month": month_prefix,
        "year": year,
        "month_num": month,
        "month_name": BULAN_ID[month],
        "total_days": num_days,
        **summary,
        "days": days,
    }


def get_date_schedule_detail(date_str: str) -> Dict[str, Any]:
    """Get 3-state schedule detail for a single YYYY-MM-DD date."""
    target_date = date.fromisoformat(date_str)
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT tanggal, hari, kategori_hari, jumlah_jadwal, status, keterangan
            FROM schedule_calendar
            WHERE tanggal = ?
            """,
            (target_date.isoformat(),),
        )
        row = cursor.fetchone()
    return _row_to_calendar_day(row) if row else _synthetic_no_data_day(target_date)


def get_date_range_schedule_details(start_iso: str, end_iso: str) -> Dict[str, Any]:
    """Get day-by-day schedule breakdown across an inclusive [start_iso..end_iso] range."""
    start_d = date.fromisoformat(start_iso)
    end_d = date.fromisoformat(end_iso)
    if end_d < start_d:
        start_d, end_d = end_d, start_d

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT tanggal, hari, kategori_hari, jumlah_jadwal, status, keterangan
            FROM schedule_calendar
            WHERE tanggal BETWEEN ? AND ?
            """,
            (start_d.isoformat(), end_d.isoformat()),
        )
        rows_by_date = {row["tanggal"]: _row_to_calendar_day(row) for row in cursor.fetchall()}

    days: List[Dict[str, Any]] = []
    cur = start_d
    while cur <= end_d:
        iso = cur.isoformat()
        days.append(rows_by_date.get(iso) or _synthetic_no_data_day(cur))
        cur += timedelta(days=1)

    summary = _summarize_days_list(days)
    return {
        "start_date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        **summary,
        "days": days,
    }


def get_weekend_schedule_summary(
    year: Optional[int] = None, month: Optional[int] = None
) -> Dict[str, Any]:
    """Return Sabtu & Minggu days split into empty, booked, and no-data buckets."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if year is not None and month is not None:
            prefix = f"{year:04d}-{month:02d}-%"
            cursor.execute(
                """
                SELECT tanggal, hari, kategori_hari, jumlah_jadwal, status, keterangan
                FROM schedule_calendar
                WHERE tanggal LIKE ? AND hari IN ('Sabtu', 'Minggu')
                ORDER BY tanggal ASC
                """,
                (prefix,),
            )
        else:
            cursor.execute(
                """
                SELECT tanggal, hari, kategori_hari, jumlah_jadwal, status, keterangan
                FROM schedule_calendar
                WHERE hari IN ('Sabtu', 'Minggu')
                ORDER BY tanggal ASC
                """
            )
        rows = [_row_to_calendar_day(r) for r in cursor.fetchall()]

    return {
        "empty_weekends": [r for r in rows if r["status"] == "KOSONG"],
        "booked_weekends": [r for r in rows if r["status"] == "ADA JADWAL"],
        "no_data_weekends": [r for r in rows if r["status"] == "TIDAK ADA DATA"],
    }


def reset_schedules(month: Optional[str] = None) -> Dict[str, int]:
    """Delete schedule_calendar rows for a specific YYYY-MM month or all months."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if month:
            cursor.execute("DELETE FROM schedule_calendar WHERE tanggal LIKE ?", (f"{month}-%",))
        else:
            cursor.execute("DELETE FROM schedule_calendar")
        deleted_days = cursor.rowcount
        conn.commit()
    return {"deleted_days": deleted_days}
