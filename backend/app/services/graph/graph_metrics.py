# ─────────────────────────────────────────────────────────────────
# MRIP - Neo4j Graph Query Metrics Registry
# In-process counters and duration statistics for every graph query
# executed through graph_query_service, plus driver connection-pool
# usage and the last synchronisation summary.
#
# Satisfies Requirement 9.4 (metrics on Neo4j query performance,
# connection pool usage and sync operation success rates).
#
# LIMITATION, ACCEPTED FOR THE CURRENT DEPLOYMENT: state lives in
# module-level dictionaries, so it is per-process and resets on every
# restart. MRIP runs as a single uvicorn process, so this is a complete
# picture today. Moving to multiple workers would need an external
# store (Prometheus / Redis) — the public API here would not change.
#
# This module never opens a Neo4j session and never runs Cypher, and it
# deliberately does NOT import graph_query_service: that module imports
# this one, so the dependency points one way only.
# ─────────────────────────────────────────────────────────────────

import logging
import threading
from typing import Any, Dict, Optional

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# ── Outcomes ──────────────────────────────────────────────────────
# The constrained vocabulary accepted by record_query(). Anything else
# is recorded as OUTCOME_FAILURE with a warning, so a caller typo can
# never silently create a phantom metric bucket.

OUTCOME_SUCCESS = "success"
OUTCOME_FAILURE = "failure"
OUTCOME_TIMEOUT = "timeout"
OUTCOME_UNAVAILABLE = "unavailable"

VALID_OUTCOMES = (
    OUTCOME_SUCCESS,
    OUTCOME_FAILURE,
    OUTCOME_TIMEOUT,
    OUTCOME_UNAVAILABLE,
)

# ── State ─────────────────────────────────────────────────────────
# Every read and every mutation of these three globals is guarded by
# _lock. Metrics are written from request threads and read from the
# /api/v1/graph/metrics handler, so plain dict mutation is not enough.

_lock = threading.Lock()

_queries: Dict[str, Dict[str, Any]] = {}
_last_sync: Optional[Dict[str, Any]] = None
_sync_counts: Dict[str, int] = {"total": 0, "success": 0, "failure": 0}


def _new_query_entry() -> Dict[str, Any]:
    return {
        "calls": 0,
        "success": 0,
        "failure": 0,
        "timeout": 0,
        "unavailable": 0,
        "cache_hits": 0,
        "cache_misses": 0,
        "duration_ms_min": None,
        "duration_ms_max": None,
        "duration_ms_last": None,
        "duration_ms_mean": None,
        # Kept only to derive the mean; excluded from the snapshot.
        "_duration_ms_total": 0.0,
        "_duration_samples": 0,
    }


def record_query(
    query_name: str,
    duration_ms: float,
    outcome: str,
    cache_hit: bool,
) -> None:
    """
    Record one graph query execution.

    outcome must be one of the OUTCOME_* constants. duration_ms is the
    wall-clock time of the whole attempt, cache served or not, so the
    mean reflects what the caller actually waited for.

    Never raises: metrics collection must not be able to fail a request.
    """
    try:
        name = str(query_name or "unknown")

        if outcome not in VALID_OUTCOMES:
            logger.warning(
                "Unknown graph query outcome %r for %s — recording as %s",
                outcome, name, OUTCOME_FAILURE,
            )
            outcome = OUTCOME_FAILURE

        try:
            duration = float(duration_ms)
        except (TypeError, ValueError):
            duration = 0.0
        if duration < 0:
            duration = 0.0

        with _lock:
            entry = _queries.get(name)
            if entry is None:
                entry = _new_query_entry()
                _queries[name] = entry

            entry["calls"] += 1
            entry[outcome] += 1
            entry["cache_hits" if cache_hit else "cache_misses"] += 1

            entry["duration_ms_last"] = round(duration, 3)
            if entry["duration_ms_min"] is None or duration < entry["duration_ms_min"]:
                entry["duration_ms_min"] = round(duration, 3)
            if entry["duration_ms_max"] is None or duration > entry["duration_ms_max"]:
                entry["duration_ms_max"] = round(duration, 3)

            entry["_duration_ms_total"] += duration
            entry["_duration_samples"] += 1
            entry["duration_ms_mean"] = round(
                entry["_duration_ms_total"] / entry["_duration_samples"], 3
            )
    except Exception as exc:  # defensive: never break the caller
        logger.warning("Could not record graph query metric: %s", exc)


def record_sync(summary: Dict[str, Any]) -> None:
    """
    Record the outcome of a graph synchronisation run.

    `summary` is the dict returned by graph_sync.sync_all(). Only the
    scalar fields needed for the metrics snapshot are copied, so the
    registry stays small and JSON-serialisable regardless of what the
    sync layer adds later.
    """
    global _last_sync

    try:
        summary = summary or {}
        success = bool(summary.get("success"))

        snapshot = {
            "available": bool(summary.get("available")),
            "success": success,
            "detail": summary.get("detail"),
            "total_nodes": summary.get("total_nodes"),
            "total_relationships": summary.get("total_relationships"),
            "duration_seconds": summary.get("duration_seconds"),
            "node_counts": summary.get("node_counts") or {},
            "relationship_counts": summary.get("relationship_counts") or {},
        }

        with _lock:
            _last_sync = snapshot
            _sync_counts["total"] += 1
            _sync_counts["success" if success else "failure"] += 1
    except Exception as exc:
        logger.warning("Could not record graph sync metric: %s", exc)


def _pool_usage() -> Dict[str, Any]:
    """
    Report connection-pool usage for the shared Neo4j driver.

    The pool is an implementation detail of the driver — `_pool` and the
    per-connection `in_use` flag are NOT part of the neo4j v5 public API
    and may disappear in a future release. Every hop is therefore probed
    with getattr and any absent attribute is reported as None rather than
    raising, so a driver upgrade degrades this section of the snapshot
    instead of breaking /api/v1/graph/metrics.

    The existing driver is read directly rather than through
    get_driver(), which would lazily *create* one: reading metrics must
    not open connections as a side effect. No driver yet simply means
    driver_active=False.
    """
    usage: Dict[str, Any] = {
        "max_pool_size": settings.NEO4J_MAX_POOL_SIZE,
        "driver_active": False,
        "connections_total": None,
        "connections_in_use": None,
        "connections_idle": None,
        "detail": "No Neo4j driver has been created in this process",
    }

    try:
        from app import graph_database

        driver = getattr(graph_database, "_driver", None)
        if driver is None:
            return usage

        usage["driver_active"] = True

        pool = getattr(driver, "_pool", None)
        connections = getattr(pool, "connections", None)
        if not isinstance(connections, dict):
            usage["detail"] = (
                "Driver active; pool internals are not exposed by this driver version"
            )
            return usage

        total = 0
        in_use = 0
        unknown_state = 0

        for pooled in connections.values():
            try:
                pooled_list = list(pooled)
            except TypeError:
                continue
            for connection in pooled_list:
                total += 1
                state = getattr(connection, "in_use", None)
                if state is None:
                    unknown_state += 1
                elif state:
                    in_use += 1

        usage["connections_total"] = total
        if unknown_state == total and total > 0:
            usage["detail"] = (
                "Driver active; per-connection in-use state is not exposed "
                "by this driver version"
            )
        else:
            usage["connections_in_use"] = in_use
            usage["connections_idle"] = total - in_use - unknown_state
            usage["detail"] = "Driver active; pool usage read from the driver"

    except Exception as exc:
        # Pool internals are unstable by definition — never propagate.
        usage["detail"] = f"Pool usage unavailable: {exc}"
        logger.debug("Neo4j pool usage probe failed: %s", exc)

    return usage


def get_metrics() -> Dict[str, Any]:
    """
    Return a JSON-serialisable snapshot of all recorded graph metrics.

    The returned structure is a deep-enough copy that callers can hold
    or mutate it without affecting the live registry.
    """
    with _lock:
        queries: Dict[str, Dict[str, Any]] = {}
        totals = {
            "calls": 0,
            "success": 0,
            "failure": 0,
            "timeout": 0,
            "unavailable": 0,
            "cache_hits": 0,
            "cache_misses": 0,
        }

        for name, entry in _queries.items():
            public = {
                key: value for key, value in entry.items() if not key.startswith("_")
            }
            queries[name] = public
            for key in totals:
                totals[key] += entry.get(key, 0)

        last_sync = dict(_last_sync) if _last_sync is not None else None
        sync_counts = dict(_sync_counts)

    cache_lookups = totals["cache_hits"] + totals["cache_misses"]
    totals["query_count"] = len(queries)
    totals["cache_hit_rate"] = (
        round(totals["cache_hits"] / cache_lookups, 4) if cache_lookups else None
    )
    totals["success_rate"] = (
        round(totals["success"] / totals["calls"], 4) if totals["calls"] else None
    )

    sync = {
        "total_runs": sync_counts["total"],
        "success_runs": sync_counts["success"],
        "failure_runs": sync_counts["failure"],
        "success_rate": (
            round(sync_counts["success"] / sync_counts["total"], 4)
            if sync_counts["total"]
            else None
        ),
        "last_sync": last_sync,
    }

    return {
        "neo4j_enabled": settings.NEO4J_ENABLED,
        "queries": queries,
        "totals": totals,
        "connection_pool": _pool_usage(),
        "sync": sync,
        "note": (
            "Metrics are in-process and reset when the application restarts "
            "(single-process deployment)."
        ),
    }


def reset_metrics() -> None:
    """Clear all recorded metrics. Used by tests to isolate assertions."""
    global _last_sync

    with _lock:
        _queries.clear()
        _last_sync = None
        _sync_counts.update({"total": 0, "success": 0, "failure": 0})
