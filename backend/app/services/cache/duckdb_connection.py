# ==============================================================================
# MRIP - DuckDB Connection & Schema Manager
# Purpose: Connects to the persistent DuckDB database file (mrip_cache.duckdb)
#          and creates required caching tables.
# ==============================================================================

import os
import duckdb

# Path where DuckDB cache file is stored
CACHE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data"))
os.makedirs(CACHE_DIR, exist_ok=True)
DUCKDB_PATH = os.path.join(CACHE_DIR, "mrip_cache.duckdb")


def get_duckdb_connection():
    """Returns a connection to the persistent DuckDB database file."""
    return duckdb.connect(DUCKDB_PATH)


def init_duckdb_schema():
    """
    Step 1: Creates all required DuckDB tables if they do not exist.
    """
    conn = get_duckdb_connection()
    try:
        # Table 1: Chatbot Conversation History
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_history (
                session_id VARCHAR,
                sales_order_id VARCHAR,
                role VARCHAR,
                content VARCHAR,
                created_at TIMESTAMP
            );
        """)

        # Table 2: Groq LLM Response Cache
        conn.execute("""
            CREATE TABLE IF NOT EXISTS llm_response_cache (
                prompt_hash VARCHAR PRIMARY KEY,
                system_prompt VARCHAR,
                user_question VARCHAR,
                llm_answer VARCHAR,
                created_at TIMESTAMP
            );
        """)

        # Table 3: Executive Dashboard Analytical Summary Cache
        conn.execute("""
            CREATE TABLE IF NOT EXISTS dashboard_summary_cache (
                cache_key VARCHAR PRIMARY KEY,
                total_orders INTEGER,
                avg_risk_score DOUBLE,
                high_risk_count INTEGER,
                revenue_at_risk DOUBLE,
                updated_at TIMESTAMP
            );
        """)

        # Table 4: Neo4j Graph Query Result Cache
        conn.execute("""
            CREATE TABLE IF NOT EXISTS graph_query_cache (
                cache_key   VARCHAR PRIMARY KEY,
                query_name  VARCHAR,
                params_json VARCHAR,
                payload     VARCHAR,      -- JSON-encoded records
                created_at  TIMESTAMP,
                expires_at  TIMESTAMP
            );
        """)

        # Table 5: Neo4j Graph Sync Audit Trail
        conn.execute("""
            CREATE TABLE IF NOT EXISTS graph_sync_audit (
                sync_id               VARCHAR PRIMARY KEY,
                started_at            TIMESTAMP,
                duration_seconds      DOUBLE,
                success               BOOLEAN,
                total_nodes           INTEGER,
                total_relationships   INTEGER,
                nodes_created         INTEGER,
                relationships_created INTEGER,
                detail                VARCHAR
            );
        """)

    finally:
        conn.close()


# Automatically initialize database schema when this module is imported
init_duckdb_schema()
