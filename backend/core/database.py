import sqlite3
import os
import hashlib
import uuid
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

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
