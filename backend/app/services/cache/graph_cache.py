# ==============================================================================
# MRIP - DuckDB Neo4j Graph Query Cache & Sync Audit Module
# Purpose: Caches Neo4j graph analysis results in DuckDB for <1ms repeat lookups
#          and records an audit trail of every graph synchronisation run.
#
# Design rules enforced here:
#   * follows the existing cache modules (llm_cache.py, dashboard_cache.py):
#     open a connection, run one statement, close it in `finally`
#   * the cache is an OPTIMISATION, never a dependency — every public
#     function catches its own exceptions, logs, and returns
#     None / False / 0 so a DuckDB fault can never break a graph analysis
#   * cache keys are sha256(query_name + canonical JSON params), so two
#     param dicts with the same pairs in a different insertion order hash
#     to the same key
#   * an expired row is a MISS and is deleted opportunistically on read
#
# Satisfies Requirements 6.4 (query caching for frequent analysis patterns),
# 9.3 (detailed error logging when graph operations fail) and 10.6 (audit
# logs of all synchronisation operations).
# ==============================================================================

import hashlib
import json
import logging
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from app.services.cache.duckdb_connection import get_duckdb_connection

logger = logging.getLogger(__name__)

# Default lifetime of a cached graph query result.
DEFAULT_TTL_SECONDS = 300


# ── Cache key ─────────────────────────────────────────────────────

def canonical_params_json(params: Optional[Dict[str, Any]]) -> str:
    """
    Params → canonical JSON string.

    `sort_keys=True` makes insertion order irrelevant; `default=str`
    keeps dates, Decimals and other non-JSON scalars from raising.
    """
    return json.dumps(params or {}, sort_keys=True, default=str)


def build_cache_key(query_name: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Deterministic sha256 key for a (query_name, params) pair.

    Exposed publicly so callers and tests can assert key stability:
    build_cache_key("q", {"a": 1, "b": 2}) == build_cache_key("q", {"b": 2, "a": 1}).
    """
    raw = f"{query_name}|{canonical_params_json(params)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ── Graph query result cache ──────────────────────────────────────

def get_cached_graph_query(
    query_name: str,
    params: Optional[Dict[str, Any]] = None,
) -> Optional[List[Dict[str, Any]]]:
    """
    Step 1: Returns the cached records for a graph query, or None on a miss.

    A row whose expires_at has passed is treated as a miss and removed
    opportunistically, so the cache table self-prunes on read traffic.
    Returns None — never raises — if DuckDB is unavailable or the stored
    payload cannot be decoded.
    """
    try:
        cache_key = build_cache_key(query_name, params)
    except Exception:
        logger.exception("Could not build graph cache key for query %s", query_name)
        return None

    conn = None
    try:
        conn = get_duckdb_connection()
        row = conn.execute(
            "SELECT payload, expires_at FROM graph_query_cache WHERE cache_key = ?",
            [cache_key],
        ).fetchone()

        if not row:
            return None

        payload_json, expires_at = row[0], row[1]

        if expires_at is not None and expires_at <= datetime.now():
            conn.execute(
                "DELETE FROM graph_query_cache WHERE cache_key = ?", [cache_key]
            )
            logger.debug("Graph cache expired for %s — evicted", query_name)
            return None

        payload = json.loads(payload_json)
        if not isinstance(payload, list):
            logger.warning(
                "Graph cache payload for %s was not a record list — treating as a miss",
                query_name,
            )
            return None
        return payload

    except Exception:
        logger.exception("Could not read graph query cache for %s", query_name)
        return None
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                logger.debug("Could not close DuckDB connection after cache read")


def set_cached_graph_query(
    query_name: str,
    params: Optional[Dict[str, Any]],
    payload: List[Dict[str, Any]],
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> bool:
    """
    Step 2: Stores graph query records under a TTL. Returns True on success.

    The payload is JSON-encoded into the VARCHAR `payload` column. A
    payload that cannot be serialised, or a DuckDB fault, returns False
    rather than raising — the caller keeps its freshly computed result.
    """
    try:
        cache_key = build_cache_key(query_name, params)
        payload_json = json.dumps(payload, default=str)
        params_json = canonical_params_json(params)
    except Exception:
        logger.exception("Could not encode graph cache entry for %s", query_name)
        return False

    conn = None
    try:
        now = datetime.now()
        expires_at = now + timedelta(seconds=int(ttl_seconds))
        conn = get_duckdb_connection()
        conn.execute(
            """
            INSERT OR REPLACE INTO graph_query_cache
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [cache_key, query_name, params_json, payload_json, now, expires_at],
        )
        return True
    except Exception:
        logger.exception("Could not write graph query cache for %s", query_name)
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                logger.debug("Could not close DuckDB connection after cache write")


def invalidate_graph_query_cache() -> int:
    """
    Step 3: Empties the graph query cache and returns the number of rows removed.

    Called after a successful sync_all() so no cached analysis can outlive
    the graph it was computed from (Requirement 10.6). Returns 0 on any
    failure instead of raising.
    """
    conn = None
    try:
        conn = get_duckdb_connection()
        row = conn.execute("SELECT count(*) FROM graph_query_cache").fetchone()
        removed = int(row[0]) if row else 0
        conn.execute("DELETE FROM graph_query_cache")
        if removed:
            logger.info("Invalidated %s cached graph query result(s)", removed)
        return removed
    except Exception:
        logger.exception("Could not invalidate the graph query cache")
        return 0
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                logger.debug("Could not close DuckDB connection after cache invalidation")


# ── Sync audit trail ──────────────────────────────────────────────

def _sum_created(stats: Any) -> int:
    """
    Sum the per-label / per-type `created` counters in a sync summary.

    `sync_all()` returns {"nodes": {"Supplier": {"rows": n, "created": n, ...}}}
    and the same shape for "relationships". Anything unexpected contributes 0.
    """
    if not isinstance(stats, dict):
        return 0
    total = 0
    for entry in stats.values():
        if isinstance(entry, dict):
            try:
                total += int(entry.get("created") or 0)
            except (TypeError, ValueError):
                continue
    return total


def append_graph_sync_audit(summary: Dict[str, Any]) -> bool:
    """
    Step 4: Records one audit row for a graph synchronisation run.

    `summary` is the dict returned by graph_sync.sync_all(). nodes_created
    and relationships_created are derived by summing the per-label and
    per-type `created` counters. Returns True on success, False on any
    failure — an audit write must never break a sync.
    """
    if not isinstance(summary, dict):
        logger.warning("Graph sync audit skipped — summary was not a dict")
        return False

    conn = None
    try:
        started_at = summary.get("started_at") or datetime.now()
        if not isinstance(started_at, datetime):
            started_at = datetime.now()

        try:
            duration_seconds = float(summary.get("duration_seconds") or 0.0)
        except (TypeError, ValueError):
            duration_seconds = 0.0

        row = [
            uuid.uuid4().hex,
            started_at,
            duration_seconds,
            bool(summary.get("success", False)),
            int(summary.get("total_nodes") or 0),
            int(summary.get("total_relationships") or 0),
            _sum_created(summary.get("nodes")),
            _sum_created(summary.get("relationships")),
            str(summary.get("detail") or ""),
        ]

        conn = get_duckdb_connection()
        conn.execute(
            """
            INSERT OR REPLACE INTO graph_sync_audit
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )
        return True
    except Exception:
        logger.exception("Could not append a graph sync audit record")
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                logger.debug("Could not close DuckDB connection after audit write")
