# ─────────────────────────────────────────────────────────────────
# MRIP - Neo4j Graph Query Service
# The SINGLE read path to Neo4j for all analysis. Every analysis
# module calls run_query() and never calls get_graph_session() directly.
#
# Six-step behaviour:
#   1. Cache lookup (DuckDB)
#   2. Session acquisition (None → available=False)
#   3. Transaction with timeout
#   4. Retry once on ServiceUnavailable / SessionExpired (Aura pause)
#   5. Cold-start resync if graph is empty after reconnect
#   6. Metrics recording and logging
#
# Satisfies Requirements 1.5, 6.1, 6.3, 6.4, 6.5, 9.3, 9.4.
# ─────────────────────────────────────────────────────────────────

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List

from app.config import get_settings
from app.graph_database import get_graph_session
from app.services.cache.graph_cache import (
    build_cache_key,
    get_cached_graph_query,
    set_cached_graph_query,
)
from app.services.graph.graph_metrics import (
    OUTCOME_FAILURE,
    OUTCOME_SUCCESS,
    OUTCOME_TIMEOUT,
    OUTCOME_UNAVAILABLE,
    record_query,
)

try:
    from neo4j.exceptions import ServiceUnavailable, SessionExpired, TransactionError
except ImportError:
    # neo4j package not installed — these will never be raised, but we
    # need the names for the except clauses to be syntactically valid.
    ServiceUnavailable = type("ServiceUnavailable", (Exception,), {})  # type: ignore[misc, assignment]
    SessionExpired = type("SessionExpired", (Exception,), {})  # type: ignore[misc, assignment]
    TransactionError = type("TransactionError", (Exception,), {})  # type: ignore[misc, assignment]

logger = logging.getLogger(__name__)

settings = get_settings()

# Retry backoff for the Aura-pause path (step 4).
_RETRY_BACKOFF_SECONDS = 1.0


@dataclass
class GraphQueryResult:
    """Result container for every graph query execution."""

    available: bool = False
    success: bool = False
    partial: bool = False
    source: str = "graph"  # "graph" or "cache"
    records: List[Dict[str, Any]] = field(default_factory=list)
    detail: str = ""
    duration_ms: float = 0.0


def run_query(
    query_name: str,
    query: str,
    params: Dict[str, Any],
    *,
    use_cache: bool = True,
    ttl_seconds: int = 300,
) -> GraphQueryResult:
    """
    Execute a read Cypher query against Neo4j with caching, retry, timeout
    handling and metrics recording.

    This is the ONLY function that analysis modules should call to read
    from the graph.
    """
    start = time.perf_counter()
    cache_hit = False

    try:
        # ── Step 1: Cache lookup ──────────────────────────────────
        if use_cache:
            cached = get_cached_graph_query(query_name, params)
            if cached is not None:
                duration_ms = (time.perf_counter() - start) * 1000
                cache_hit = True
                record_query(query_name, duration_ms, OUTCOME_SUCCESS, cache_hit=True)
                return GraphQueryResult(
                    available=True,
                    success=True,
                    partial=False,
                    source="cache",
                    records=cached,
                    detail="Cache hit",
                    duration_ms=round(duration_ms, 3),
                )

        # ── Step 2: Acquire session ───────────────────────────────
        result = _execute_with_retry(query_name, query, params)

        # ── Step 6: Record metrics ────────────────────────────────
        duration_ms = (time.perf_counter() - start) * 1000
        result.duration_ms = round(duration_ms, 3)

        outcome = _outcome_for(result)
        record_query(query_name, duration_ms, outcome, cache_hit=False)

        # Cache successful full results
        if result.success and not result.partial and use_cache:
            set_cached_graph_query(query_name, params, result.records, ttl_seconds)

        return result

    except Exception as exc:
        duration_ms = (time.perf_counter() - start) * 1000
        record_query(query_name, duration_ms, OUTCOME_FAILURE, cache_hit=False)
        logger.error(
            "Unexpected error in graph query %s (params keys: %s): %s",
            query_name,
            list(params.keys()) if params else [],
            exc,
        )
        return GraphQueryResult(
            available=True,
            success=False,
            partial=False,
            source="graph",
            records=[],
            detail=f"Unexpected error: {type(exc).__name__}",
            duration_ms=round(duration_ms, 3),
        )


def _execute_with_retry(
    query_name: str,
    query: str,
    params: Dict[str, Any],
) -> GraphQueryResult:
    """
    Open a session, run the query in a transaction with timeout.
    Retries ONCE on ServiceUnavailable or SessionExpired (Aura pause path).
    After a successful reconnect on an empty graph, triggers a cold-start resync.
    """
    attempt = 0
    max_attempts = 2  # initial + one retry

    while attempt < max_attempts:
        attempt += 1

        with get_graph_session() as session:
            if session is None:
                return GraphQueryResult(
                    available=False,
                    success=False,
                    source="graph",
                    detail="Neo4j is unavailable (session is None)",
                )

            try:
                records = _run_in_transaction(session, query, params)
                # ── Step 5: Cold-start resync ─────────────────────
                # On a successful reconnect (attempt > 1), check if the
                # graph is empty and resync if needed.
                if attempt > 1:
                    records = _cold_start_resync_if_needed(
                        session, query, params, records
                    )

                return GraphQueryResult(
                    available=True,
                    success=True,
                    partial=False,
                    source="graph",
                    records=records,
                    detail="Query executed successfully",
                )

            except (ServiceUnavailable, SessionExpired) as exc:
                # ── Step 4: Retry once after backoff ──────────────
                if attempt < max_attempts:
                    logger.warning(
                        "Neo4j transient error on query %s (attempt %d/%d, "
                        "params keys: %s): %s — retrying after %.1fs backoff",
                        query_name,
                        attempt,
                        max_attempts,
                        list(params.keys()) if params else [],
                        type(exc).__name__,
                        _RETRY_BACKOFF_SECONDS,
                    )
                    time.sleep(_RETRY_BACKOFF_SECONDS)
                    continue
                else:
                    logger.error(
                        "Neo4j unavailable after retry for query %s "
                        "(params keys: %s): %s",
                        query_name,
                        list(params.keys()) if params else [],
                        exc,
                    )
                    return GraphQueryResult(
                        available=False,
                        success=False,
                        source="graph",
                        detail=f"Neo4j unavailable after retry: {type(exc).__name__}",
                    )

            except TransactionError as exc:
                # ── Step 3: Timeout handling ──────────────────────
                # TransactionError during consume() signals a timeout.
                logger.warning(
                    "Neo4j transaction timeout on query %s (params keys: %s): %s",
                    query_name,
                    list(params.keys()) if params else [],
                    exc,
                )
                return GraphQueryResult(
                    available=True,
                    success=False,
                    partial=True,
                    source="graph",
                    records=[],
                    detail=f"Transaction timeout: {type(exc).__name__}",
                )

    # Should not reach here, but just in case:
    return GraphQueryResult(
        available=False,
        success=False,
        source="graph",
        detail="Exhausted retry attempts",
    )


def _run_in_transaction(
    session: Any,
    query: str,
    params: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Run a query inside a transaction with the configured timeout.
    Returns a list of record dicts.
    """
    timeout = float(settings.NEO4J_QUERY_TIMEOUT)
    tx = session.begin_transaction(timeout=timeout)
    try:
        result = tx.run(query, **params)
        records = [dict(record) for record in result]
        result.consume()
        tx.commit()
        return records
    except Exception:
        # Rollback on any error, then re-raise for the caller to handle.
        try:
            tx.rollback()
        except Exception:
            pass
        raise


def _cold_start_resync_if_needed(
    session: Any,
    query: str,
    params: Dict[str, Any],
    initial_records: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Step 5: After a successful reconnect, if the graph is empty,
    run sync_all() once and re-execute the query.

    sync_all and get_graph_counts are imported lazily here to avoid a
    circular import — graph_sync imports graph_schema which is fine, but
    graph_query_service ↔ graph_sync would be circular if both are
    top-level imports.
    """
    try:
        # Lazy import to avoid circular dependency:
        # graph_query_service → graph_sync → graph_schema is fine,
        # but graph_sync also uses cache modules that reference back.
        from app.services.graph.graph_sync import get_graph_counts, sync_all

        counts = get_graph_counts()
        total_nodes = counts.get("total_nodes", 0)

        if total_nodes == 0:
            logger.info(
                "Graph is empty after reconnect — triggering cold-start resync"
            )
            sync_all()
            # Re-run the original query after resync
            return _run_in_transaction(session, query, params)

    except Exception as exc:
        logger.warning(
            "Cold-start resync check failed: %s — returning initial records",
            exc,
        )

    return initial_records


def _outcome_for(result: GraphQueryResult) -> str:
    """Map a GraphQueryResult to a metrics outcome constant."""
    if not result.available:
        return OUTCOME_UNAVAILABLE
    if result.partial:
        return OUTCOME_TIMEOUT
    if result.success:
        return OUTCOME_SUCCESS
    return OUTCOME_FAILURE
