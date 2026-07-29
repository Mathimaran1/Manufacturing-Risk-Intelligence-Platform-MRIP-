# ==============================================================================
# MRIP - DuckDB Chat History Cache Module
# Purpose: Saves and retrieves Admin chatbot conversation logs from DuckDB.
# ==============================================================================

from typing import List, Dict, Optional
from datetime import datetime
from app.services.cache.duckdb_connection import get_duckdb_connection


def save_chat_message_to_duckdb(session_id: str, sales_order_id: Optional[str], role: str, content: str):
    """
    Step 1: Saves a single chat turn (user or assistant) to DuckDB.
    """
    conn = get_duckdb_connection()
    try:
        now = datetime.now()
        conn.execute(
            "INSERT INTO chat_history VALUES (?, ?, ?, ?, ?)",
            [session_id or "default_session", sales_order_id or "", role, content, now]
        )
    finally:
        conn.close()


def get_chat_history_from_duckdb(session_id: str, limit: int = 10) -> List[Dict[str, str]]:
    """
    Step 2: Fetches recent conversation turns for a session from DuckDB.
    """
    conn = get_duckdb_connection()
    try:
        results = conn.execute(
            """
            SELECT role, content FROM chat_history 
            WHERE session_id = ? 
            ORDER BY created_at DESC 
            LIMIT ?
            """,
            [session_id or "default_session", limit]
        ).fetchall()

        # Reverse so older messages come first for LLM prompt context
        history = [{"role": row[0], "content": row[1]} for row in reversed(results)]
        return history
    finally:
        conn.close()
