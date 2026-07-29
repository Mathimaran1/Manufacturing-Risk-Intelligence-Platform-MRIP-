# ==============================================================================
# MRIP - DuckDB Cache Forwarding Shim
# Purpose: Re-exports DuckDB caching functions from modular package app.services.cache
# ==============================================================================

from app.services.cache import (
    get_duckdb_connection,
    init_duckdb_schema,
    save_chat_message_to_duckdb,
    get_chat_history_from_duckdb,
    compute_prompt_hash,
    get_cached_llm_response_from_duckdb,
    save_llm_response_to_duckdb,
    get_cached_dashboard_summary_from_duckdb,
    set_cached_dashboard_summary_in_duckdb,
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
]
