# ─────────────────────────────────────────────────────────────────
# MRIP - Shared Root-Cause Analysis Helpers
#
# Pure utility functions used by both the Neo4j graph engine and the
# Python/SQLAlchemy fallback engine (root_cause_graph_engine.py).
# This module is intentionally import-side-effect free: importing it
# does NOT require a live Neo4j connection or open any database session.
# ─────────────────────────────────────────────────────────────────

from typing import Any, Dict, List, Optional


def select_primary_supplier(
    candidates: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Select the primary (best) supplier from a list of candidate dicts.

    Deterministic ordering:
        1. lead_time  ASC  (None → +inf for sorting purposes)
        2. unit_price ASC  (None → +inf for sorting purposes)
        3. supplier_id ASC (tiebreaker, guarantees determinism)

    Returns the first candidate after sorting, or None if the list is empty.
    The returned dict is the original dict — additional keys are passed through
    unchanged.
    """
    if not candidates:
        return None

    def _sort_key(c: Dict[str, Any]) -> tuple:
        lead_time = c.get("lead_time")
        unit_price = c.get("unit_price")
        supplier_id = c.get("supplier_id", "")

        return (
            float("inf") if lead_time is None else lead_time,
            float("inf") if unit_price is None else unit_price,
            supplier_id,
        )

    sorted_candidates = sorted(candidates, key=_sort_key)
    return sorted_candidates[0]
