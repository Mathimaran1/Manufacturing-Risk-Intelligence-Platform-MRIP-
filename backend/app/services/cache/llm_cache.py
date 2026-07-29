# ==============================================================================
# MRIP - DuckDB LLM Prompt & Response Cache Module
# Purpose: Hashes Groq LLM prompts and caches responses in DuckDB for <1ms lookup.
# ==============================================================================

import hashlib
from typing import Optional
from datetime import datetime
from app.services.cache.duckdb_connection import get_duckdb_connection


def compute_prompt_hash(system_prompt: str, user_question: str) -> str:
    """Helper function to convert system prompt + user question into MD5 hash key."""
    raw = f"{system_prompt.strip()}||{user_question.strip()}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def get_cached_llm_response_from_duckdb(system_prompt: str, user_question: str) -> Optional[str]:
    """
    Step 1: Checks DuckDB to see if an identical LLM prompt was answered previously.
    """
    prompt_hash = compute_prompt_hash(system_prompt, user_question)
    conn = get_duckdb_connection()
    try:
        row = conn.execute(
            "SELECT llm_answer FROM llm_response_cache WHERE prompt_hash = ?",
            [prompt_hash]
        ).fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def save_llm_response_to_duckdb(system_prompt: str, user_question: str, llm_answer: str):
    """
    Step 2: Saves a new LLM answer into DuckDB cache for future instant lookup.
    """
    prompt_hash = compute_prompt_hash(system_prompt, user_question)
    conn = get_duckdb_connection()
    try:
        now = datetime.now()
        conn.execute(
            """
            INSERT OR REPLACE INTO llm_response_cache 
            VALUES (?, ?, ?, ?, ?)
            """,
            [prompt_hash, system_prompt, user_question, llm_answer, now]
        )
    finally:
        conn.close()
