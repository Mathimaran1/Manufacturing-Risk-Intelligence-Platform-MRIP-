# ─────────────────────────────────────────────────────────────────
# MRIP - Neo4j Graph Schema Bootstrap
# Creates the uniqueness constraints (and their backing indexes) for
# every node key in the Supply Chain Graph. Idempotent: every command
# uses IF NOT EXISTS, so running it repeatedly is safe.
#
# Satisfies Requirements 3.1 (node types) and 6.2 (indexes on the
# node keys used by frequent queries).
# ─────────────────────────────────────────────────────────────────

import logging
from typing import Any, Dict, List, Set

from app.graph_database import get_graph_session

logger = logging.getLogger(__name__)

# (label, key property) — the five synchronised node types.
# These are module constants, never user input, so they are safe to
# interpolate into Cypher (constraint DDL cannot take parameters).
NODE_KEYS: List[tuple] = [
    ("Supplier", "supplier_id"),
    ("Material", "material_id"),
    ("Product", "product_id"),
    ("SalesOrder", "sales_order_id"),
    ("PurchaseOrder", "purchase_order_id"),
]

NEO4J_UNAVAILABLE_DETAIL = (
    "Neo4j is unavailable — graph schema bootstrap skipped. "
    "Core MRIP functionality is unaffected."
)


def constraint_name(label: str, key: str) -> str:
    """Deterministic constraint name so re-runs match the existing constraint."""
    return f"{label.lower()}_{key}_unique"


def constraint_statement(label: str, key: str) -> str:
    """Cypher DDL creating a uniqueness constraint, which also creates an index."""
    return (
        f"CREATE CONSTRAINT {constraint_name(label, key)} IF NOT EXISTS "
        f"FOR (n:{label}) REQUIRE n.{key} IS UNIQUE"
    )


def existing_constraint_names(session) -> Set[str]:
    """Names of the constraints currently defined in the database."""
    try:
        result = session.run("SHOW CONSTRAINTS YIELD name RETURN name")
        return {record["name"] for record in result}
    except Exception as exc:  # older/limited deployments may not support SHOW
        logger.warning("Could not list Neo4j constraints: %s", exc)
        return set()


def ensure_schema_with_session(session) -> Dict[str, Any]:
    """
    Create every node-key constraint using an already-open session.

    Returns a summary of which constraints were created by this call and
    which were already present. Never raises.
    """
    before = existing_constraint_names(session)

    created: List[str] = []
    existing: List[str] = []
    failed: Dict[str, str] = {}

    for label, key in NODE_KEYS:
        name = constraint_name(label, key)
        if name in before:
            existing.append(name)
            continue
        try:
            session.run(constraint_statement(label, key)).consume()
            created.append(name)
        except Exception as exc:
            failed[name] = str(exc)
            logger.error("Could not create constraint %s: %s", name, exc)

    after = existing_constraint_names(session)
    expected = [constraint_name(label, key) for label, key in NODE_KEYS]

    return {
        "available": True,
        "success": not failed,
        "detail": (
            f"{len(created)} constraint(s) created, {len(existing)} already present"
            if not failed
            else f"{len(failed)} constraint(s) could not be created"
        ),
        "created": created,
        "existing": existing,
        "failed": failed,
        "constraints": [name for name in expected if name in after] or expected,
    }


def ensure_schema() -> Dict[str, Any]:
    """
    Ensure the graph schema exists, opening its own session.

    Degrades gracefully (Requirement 1.5): when Neo4j is unavailable the
    result carries available=False instead of raising.
    """
    with get_graph_session() as session:
        if session is None:
            logger.info("Skipping Neo4j schema bootstrap — database unavailable")
            return {
                "available": False,
                "success": False,
                "detail": NEO4J_UNAVAILABLE_DETAIL,
                "created": [],
                "existing": [],
                "failed": {},
                "constraints": [],
            }
        try:
            return ensure_schema_with_session(session)
        except Exception as exc:
            logger.exception("Neo4j schema bootstrap failed")
            return {
                "available": True,
                "success": False,
                "detail": f"Graph schema bootstrap failed: {exc}",
                "created": [],
                "existing": [],
                "failed": {},
                "constraints": [],
            }
