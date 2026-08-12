# ==============================================================================
# MRIP - DuckDB Dashboard Analytics Cache Module
# Purpose: Caches pre-aggregated dashboard summary metrics in DuckDB for <1ms response times.
# ==============================================================================

from typing import Dict, Any, Optional
from datetime import datetime
from app.services.cache.duckdb_connection import get_duckdb_connection


def get_cached_dashboard_summary_from_duckdb() -> Optional[Dict[str, Any]]:
    """
    Step 1: Retrieves pre-aggregated dashboard summary metrics from DuckDB.
    """
    conn = get_duckdb_connection()
    try:
        row = conn.execute(
            "SELECT total_orders, avg_risk_score, high_risk_count, revenue_at_risk, updated_at "
            "FROM dashboard_summary_cache "
            "WHERE cache_key = 'main_summary' AND updated_at > now() - INTERVAL 5 MINUTE"
        ).fetchone()

        if row:
            return {
                "total_orders": row[0],
                "average_risk_score": round(row[1], 2),
                "high_risk_orders_count": row[2],
                "total_revenue_at_risk": round(row[3], 2),
                "cache_timestamp": str(row[4]),
                "cached_by": "DuckDB Analytics Engine"
            }
        return None
    finally:
        conn.close()


def set_cached_dashboard_summary_in_duckdb(
    total_orders: int,
    avg_risk_score: float,
    high_risk_count: int,
    revenue_at_risk: float
):
    """
    Step 2: Saves pre-aggregated dashboard summary metrics to DuckDB.
    """
    conn = get_duckdb_connection()
    try:
        now = datetime.now()
        conn.execute(
            """
            INSERT OR REPLACE INTO dashboard_summary_cache 
            VALUES ('main_summary', ?, ?, ?, ?, ?)
            """,
            [total_orders, float(avg_risk_score), high_risk_count, float(revenue_at_risk), now]
        )
    finally:
        conn.close()
