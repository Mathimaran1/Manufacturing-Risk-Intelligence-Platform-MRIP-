# ==============================================================================
# MRIP - Cache Package
# Purpose: Exports all DuckDB connection, chat, LLM, and dashboard caching functions.
# ==============================================================================

from app.services.cache.duckdb_connection import get_duckdb_connection, init_duckdb_schema
from app.services.cache.chat_cache import save_chat_message_to_duckdb, get_chat_history_from_duckdb
from app.services.cache.llm_cache import compute_prompt_hash, get_cached_llm_response_from_duckdb, save_llm_response_to_duckdb
from app.services.cache.dashboard_cache import get_cached_dashboard_summary_from_duckdb, set_cached_dashboard_summary_in_duckdb
from app.services.cache.graph_cache import (
    build_cache_key,
    get_cached_graph_query,
    set_cached_graph_query,
    invalidate_graph_query_cache,
    append_graph_sync_audit,
)

__all__ = [
    "get_duckdb_connection",
    "init_duckdb_schema",
    "save_chat_message_to_duckdb",
    "get_chat_history_from_duckdb",
    "compute_prompt_hash",
    "get_cached_llm_response_from_duckdb",
    "save_llm_response_to_duckdb",
    "get_cached_dashboard_summary_from_duckdb",
    "set_cached_dashboard_summary_in_duckdb",
    "build_cache_key",
    "get_cached_graph_query",
    "set_cached_graph_query",
    "invalidate_graph_query_cache",
    "append_graph_sync_audit",
]
