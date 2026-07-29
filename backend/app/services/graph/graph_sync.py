# ─────────────────────────────────────────────────────────────────
# MRIP - PostgreSQL → Neo4j Entity Synchronisation
#
# Reads the manufacturing entities from PostgreSQL (SQLAlchemy) and
# projects them into the Neo4j Supply Chain Graph.
#
# Design rules enforced here:
#   * every write is a MERGE on the node key / relationship pattern, so
#     re-running sync_all() is idempotent and never duplicates data
#   * ALL nodes are written before ANY relationship, so relationship
#     MATCHes always find their endpoints
#   * writes are batched with UNWIND $rows and fully parameterised —
#     no value is ever concatenated into Cypher
#   * Decimal → float and date → ISO string conversion happens before
#     anything reaches the driver (the driver cannot serialise Decimal)
#   * when Neo4j is unavailable every function returns a result with
#     available=False instead of raising (Requirement 1.5)
#
# Satisfies Requirement 2 (entity synchronisation) and Requirement 3
# (graph model schema). Users, notifications and risk assessments are
# deliberately NOT synchronised — they stay in PostgreSQL only.
# ─────────────────────────────────────────────────────────────────

import logging
import time
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.graph_database import get_graph_session
from app.models import (
    BOM,
    Inventory,
    Material,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    SalesOrder,
    Supplier,
    SupplierMaterial,
)
from app.services.cache.graph_cache import (
    append_graph_sync_audit,
    invalidate_graph_query_cache,
)
from app.services.graph.graph_schema import NODE_KEYS, ensure_schema_with_session

logger = logging.getLogger(__name__)

# Rows per Cypher transaction. Keeps transactions small enough for Aura
# free-tier memory limits while staying far faster than row-by-row writes.
BATCH_SIZE = 500

NODE_LABELS: List[str] = [label for label, _ in NODE_KEYS]
NODE_KEY_BY_LABEL: Dict[str, str] = {label: key for label, key in NODE_KEYS}

# (relationship type, start label, end label)
RELATIONSHIP_SPECS: List[tuple] = [
    ("ORDERS", "SalesOrder", "Product"),
    ("REQUIRES", "Product", "Material"),
    ("SUPPLIES", "Supplier", "Material"),
    ("PROCURES", "PurchaseOrder", "Material"),
    ("FULFILLS", "PurchaseOrder", "SalesOrder"),
    ("ISSUED_TO", "PurchaseOrder", "Supplier"),
]

RELATIONSHIP_TYPES: List[str] = [rel for rel, _, _ in RELATIONSHIP_SPECS]

NEO4J_UNAVAILABLE_DETAIL = (
    "Neo4j is unavailable — graph sync skipped. "
    "Core MRIP functionality and PostgreSQL analysis are unaffected."
)


# ── Type conversion ───────────────────────────────────────────────
# The Neo4j driver raises on Python Decimal and prefers plain scalars,
# so every value is normalised before it leaves this module.

def to_float(value: Any) -> Optional[float]:
    """Decimal/int/str → float. None stays None. Unparseable → None."""
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        logger.warning("Could not convert %r to float — storing null", value)
        return None


def to_int(value: Any) -> Optional[int]:
    """Decimal/float/str → int. None stays None. Unparseable → None."""
    if value is None:
        return None
    if isinstance(value, Decimal):
        return int(value)
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    try:
        return int(value)
    except (TypeError, ValueError):
        logger.warning("Could not convert %r to int — storing null", value)
        return None


def to_iso_date(value: Any) -> Optional[str]:
    """date/datetime → ISO 'YYYY-MM-DD' string. None stays None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def sanitize(value: Any) -> Any:
    """
    Recursively make a value safe for the Neo4j driver.

    Belt-and-braces guard applied to every batch: even if a builder misses
    a conversion, no Decimal, date or datetime reaches the wire.
    """
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: sanitize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize(item) for item in value]
    return value


# ── Cypher builders ───────────────────────────────────────────────
# Labels, keys and relationship types come from the module constants
# above, never from caller input, so interpolating them is safe. All
# *values* travel as the $rows parameter.

def node_query(label: str) -> str:
    key = NODE_KEY_BY_LABEL[label]
    return (
        "UNWIND $rows AS row\n"
        f"MERGE (n:{label} {{{key}: row.{key}}})\n"
        "SET n += row"
    )


def relationship_query(rel_type: str, start_label: str, end_label: str) -> str:
    start_key = NODE_KEY_BY_LABEL[start_label]
    end_key = NODE_KEY_BY_LABEL[end_label]
    return (
        "UNWIND $rows AS row\n"
        f"MATCH (a:{start_label} {{{start_key}: row.start}})\n"
        f"MATCH (b:{end_label} {{{end_key}: row.end}})\n"
        f"MERGE (a)-[r:{rel_type}]->(b)\n"
        "SET r += row.props"
    )


# ── PostgreSQL row builders ───────────────────────────────────────

def supplier_rows(db: Session) -> List[Dict[str, Any]]:
    return [
        {
            "supplier_id": s.supplier_id,
            "supplier_name": s.supplier_name,
            "trust_score": to_float(s.trust_score),
            "status": s.status,
            "total_orders": to_int(s.total_orders),
            "completed_orders": to_int(s.completed_orders),
            "rejected_orders": to_int(s.rejected_orders),
            "counter_proposals": to_int(s.counter_proposals),
            "city": s.city,
            "state": s.state,
            "country": s.country,
        }
        for s in db.scalars(select(Supplier)).all()
    ]


def material_rows(db: Session) -> List[Dict[str, Any]]:
    """
    Materials joined 1:1 with their inventory row.

    reorder_level and safety_stock live on `materials`; current_stock,
    reserved_stock, available_stock and inventory_status live on
    `inventory`. The join is an OUTER join because a material may exist
    without an inventory record.
    """
    stmt = select(Material, Inventory).outerjoin(
        Inventory, Inventory.material_id == Material.material_id
    )
    rows = []
    for material, inventory in db.execute(stmt).all():
        rows.append(
            {
                "material_id": material.material_id,
                "material_name": material.material_name,
                "category": material.category,
                "unit": material.unit,
                "unit_cost": to_float(material.unit_cost),
                "reorder_level": to_int(material.reorder_level),
                "safety_stock": to_int(material.safety_stock),
                "current_stock": to_int(inventory.current_stock) if inventory else None,
                "reserved_stock": to_int(inventory.reserved_stock) if inventory else None,
                "available_stock": to_int(inventory.available_stock) if inventory else None,
                "inventory_status": inventory.inventory_status if inventory else None,
            }
        )
    return rows


def product_rows(db: Session) -> List[Dict[str, Any]]:
    return [
        {
            "product_id": p.product_id,
            "product_name": p.product_name,
            "category": p.category,
            "unit_price": to_float(p.unit_price),
        }
        for p in db.scalars(select(Product)).all()
    ]


def sales_order_rows(db: Session) -> List[Dict[str, Any]]:
    return [
        {
            "sales_order_id": o.sales_order_id,
            "customer_name": o.customer_name,
            "order_quantity": to_int(o.order_quantity),
            "order_date": to_iso_date(o.order_date),
            "required_delivery_date": to_iso_date(o.required_delivery_date),
            "status": o.status,
        }
        for o in db.scalars(select(SalesOrder)).all()
    ]


def purchase_order_rows(db: Session) -> List[Dict[str, Any]]:
    return [
        {
            "purchase_order_id": po.purchase_order_id,
            "order_date": to_iso_date(po.order_date),
            "expected_delivery_date": to_iso_date(po.expected_delivery_date),
            "status": po.status,
            "proposed_quantity": to_int(po.proposed_quantity),
            "proposed_delivery_date": to_iso_date(po.proposed_delivery_date),
            "proposed_unit_price": to_float(po.proposed_unit_price),
            "counter_proposal_notes": po.counter_proposal_notes,
            "rejection_reason": po.rejection_reason,
        }
        for po in db.scalars(select(PurchaseOrder)).all()
    ]


NODE_ROW_BUILDERS: Dict[str, Callable[[Session], List[Dict[str, Any]]]] = {
    "Supplier": supplier_rows,
    "Material": material_rows,
    "Product": product_rows,
    "SalesOrder": sales_order_rows,
    "PurchaseOrder": purchase_order_rows,
}


# Junction tables collapse into relationships — they never become nodes.

def orders_rows(db: Session) -> List[Dict[str, Any]]:
    """(:SalesOrder)-[:ORDERS]->(:Product) from sales_orders.product_id."""
    return [
        {
            "start": o.sales_order_id,
            "end": o.product_id,
            "props": {"order_quantity": to_int(o.order_quantity)},
        }
        for o in db.scalars(select(SalesOrder)).all()
    ]


def requires_rows(db: Session) -> List[Dict[str, Any]]:
    """(:Product)-[:REQUIRES]->(:Material) from the bom table."""
    return [
        {
            "start": b.product_id,
            "end": b.material_id,
            "props": {"quantity_required": to_int(b.quantity_required)},
        }
        for b in db.scalars(select(BOM)).all()
    ]


def supplies_rows(db: Session) -> List[Dict[str, Any]]:
    """(:Supplier)-[:SUPPLIES]->(:Material) from supplier_materials."""
    return [
        {
            "start": sm.supplier_id,
            "end": sm.material_id,
            "props": {
                "unit_price": to_float(sm.unit_price),
                "lead_time": to_int(sm.lead_time),
                "maximum_capacity": to_int(sm.maximum_capacity),
            },
        }
        for sm in db.scalars(select(SupplierMaterial)).all()
    ]


def procures_rows(db: Session) -> List[Dict[str, Any]]:
    """(:PurchaseOrder)-[:PROCURES]->(:Material) from purchase_order_items."""
    return [
        {
            "start": item.purchase_order_id,
            "end": item.material_id,
            "props": {
                "quantity": to_int(item.quantity),
                "unit_price": to_float(item.unit_price),
                "total_price": to_float(item.total_price),
            },
        }
        for item in db.scalars(select(PurchaseOrderItem)).all()
    ]


def fulfills_rows(db: Session) -> List[Dict[str, Any]]:
    """(:PurchaseOrder)-[:FULFILLS]->(:SalesOrder) from purchase_orders.sales_order_id."""
    return [
        {"start": po.purchase_order_id, "end": po.sales_order_id, "props": {}}
        for po in db.scalars(select(PurchaseOrder)).all()
        if po.sales_order_id
    ]


def issued_to_rows(db: Session) -> List[Dict[str, Any]]:
    """(:PurchaseOrder)-[:ISSUED_TO]->(:Supplier) from purchase_orders.supplier_id."""
    return [
        {
            "start": po.purchase_order_id,
            "end": po.supplier_id,
            "props": {"status": po.status},
        }
        for po in db.scalars(select(PurchaseOrder)).all()
        if po.supplier_id
    ]


RELATIONSHIP_ROW_BUILDERS: Dict[str, Callable[[Session], List[Dict[str, Any]]]] = {
    "ORDERS": orders_rows,
    "REQUIRES": requires_rows,
    "SUPPLIES": supplies_rows,
    "PROCURES": procures_rows,
    "FULFILLS": fulfills_rows,
    "ISSUED_TO": issued_to_rows,
}


# ── Batched writes ────────────────────────────────────────────────

def _counter(summary: Any, name: str) -> int:
    counters = getattr(summary, "counters", None)
    return int(getattr(counters, name, 0) or 0)


def _run_chunk(tx, query: str, rows: List[Dict[str, Any]]):
    return tx.run(query, rows=rows).consume()


def write_batches(session, query: str, rows: List[Dict[str, Any]]) -> Dict[str, int]:
    """
    Write rows in parameterised UNWIND batches.

    Returns {"rows": submitted, "created": entities created,
    "properties_set": properties written}. On a re-run of unchanged data
    "created" is 0, which is the observable proof of idempotency.
    """
    stats = {"rows": 0, "created": 0, "properties_set": 0}

    for start in range(0, len(rows), BATCH_SIZE):
        chunk = [sanitize(row) for row in rows[start:start + BATCH_SIZE]]
        summary = session.execute_write(_run_chunk, query, chunk)
        stats["rows"] += len(chunk)
        stats["created"] += (
            _counter(summary, "nodes_created") + _counter(summary, "relationships_created")
        )
        stats["properties_set"] += _counter(summary, "properties_set")

    return stats


# ── Counting / verification ───────────────────────────────────────

def counts_with_session(session) -> Dict[str, Any]:
    """Node counts by label and relationship counts by type."""
    node_counts: Dict[str, int] = {}
    for label in NODE_LABELS:
        record = session.run(f"MATCH (n:{label}) RETURN count(n) AS total").single()
        node_counts[label] = int(record["total"]) if record else 0

    relationship_counts: Dict[str, int] = {}
    for rel_type in RELATIONSHIP_TYPES:
        record = session.run(
            f"MATCH ()-[r:{rel_type}]->() RETURN count(r) AS total"
        ).single()
        relationship_counts[rel_type] = int(record["total"]) if record else 0

    return {
        "node_counts": node_counts,
        "relationship_counts": relationship_counts,
        "total_nodes": sum(node_counts.values()),
        "total_relationships": sum(relationship_counts.values()),
    }


def get_graph_counts() -> Dict[str, Any]:
    """
    Current graph contents, for verifying alignment with PostgreSQL.

    Degrades gracefully when Neo4j is unavailable.
    """
    with get_graph_session() as session:
        if session is None:
            return {
                "available": False,
                "success": False,
                "detail": NEO4J_UNAVAILABLE_DETAIL,
                "node_counts": {},
                "relationship_counts": {},
                "total_nodes": 0,
                "total_relationships": 0,
            }
        try:
            counts = counts_with_session(session)
            return {
                "available": True,
                "success": True,
                "detail": (
                    f"{counts['total_nodes']} nodes and "
                    f"{counts['total_relationships']} relationships in the graph"
                ),
                **counts,
            }
        except Exception as exc:
            logger.exception("Could not read Neo4j graph counts")
            return {
                "available": True,
                "success": False,
                "detail": f"Could not read graph counts: {exc}",
                "node_counts": {},
                "relationship_counts": {},
                "total_nodes": 0,
                "total_relationships": 0,
            }


# ── Full sync ─────────────────────────────────────────────────────

def sync_all() -> Dict[str, Any]:
    """
    Full PostgreSQL → Neo4j projection.

    Order of operations: ensure the schema, write every node, then write
    every relationship. Idempotent — running it twice leaves identical
    counts. It never deletes anything; use clear_graph() explicitly for a
    from-scratch rebuild.
    """
    started = time.perf_counter()

    node_stats: Dict[str, Dict[str, int]] = {}
    relationship_stats: Dict[str, Dict[str, int]] = {}

    with get_graph_session() as session:
        if session is None:
            logger.info("Skipping graph sync — Neo4j unavailable")
            return {
                "available": False,
                "success": False,
                "detail": NEO4J_UNAVAILABLE_DETAIL,
                "constraints": {"created": [], "existing": []},
                "nodes": {},
                "relationships": {},
                "node_counts": {},
                "relationship_counts": {},
                "total_nodes": 0,
                "total_relationships": 0,
                "duration_seconds": round(time.perf_counter() - started, 3),
            }

        try:
            schema_summary = ensure_schema_with_session(session)

            # Read everything from PostgreSQL first, then write.
            db = SessionLocal()
            try:
                node_rows = {
                    label: builder(db) for label, builder in NODE_ROW_BUILDERS.items()
                }
                relationship_rows = {
                    rel_type: builder(db)
                    for rel_type, builder in RELATIONSHIP_ROW_BUILDERS.items()
                }
            finally:
                db.close()

            # All nodes before any relationship, so every MATCH resolves.
            for label in NODE_LABELS:
                node_stats[label] = write_batches(
                    session, node_query(label), node_rows[label]
                )
                logger.info("Synced %s nodes: %s", label, node_stats[label])

            for rel_type, start_label, end_label in RELATIONSHIP_SPECS:
                relationship_stats[rel_type] = write_batches(
                    session,
                    relationship_query(rel_type, start_label, end_label),
                    relationship_rows[rel_type],
                )
                logger.info("Synced %s relationships: %s", rel_type, relationship_stats[rel_type])

            counts = counts_with_session(session)

            result = {
                "available": True,
                "success": True,
                "detail": (
                    f"Graph sync complete: {counts['total_nodes']} nodes, "
                    f"{counts['total_relationships']} relationships"
                ),
                "constraints": {
                    "created": schema_summary.get("created", []),
                    "existing": schema_summary.get("existing", []),
                },
                "nodes": node_stats,
                "relationships": relationship_stats,
                **counts,
                "duration_seconds": round(time.perf_counter() - started, 3),
            }

            # Post-sync hooks: cache invalidation and audit trail.
            # Failures here must never alter or mask the sync result.
            try:
                invalidate_graph_query_cache()
            except Exception:
                logger.warning("Cache invalidation failed after successful sync", exc_info=True)

            try:
                append_graph_sync_audit(result)
            except Exception:
                logger.warning("Audit append failed after successful sync", exc_info=True)

            return result

        except Exception as exc:
            logger.exception("Graph sync failed")
            result = {
                "available": True,
                "success": False,
                "detail": f"Graph sync failed: {exc}",
                "constraints": {"created": [], "existing": []},
                "nodes": node_stats,
                "relationships": relationship_stats,
                "node_counts": {},
                "relationship_counts": {},
                "total_nodes": 0,
                "total_relationships": 0,
                "duration_seconds": round(time.perf_counter() - started, 3),
            }

            # Audit the failure — must not propagate or change result.
            try:
                append_graph_sync_audit(result)
            except Exception:
                logger.warning("Audit append failed after failed sync", exc_info=True)

            return result


def clear_graph() -> Dict[str, Any]:
    """
    Delete every node and relationship in the configured Neo4j database.

    Kept deliberately separate from sync_all() so a rebuild is always an
    explicit operator decision — sync_all() never calls this.
    """
    with get_graph_session() as session:
        if session is None:
            return {
                "available": False,
                "success": False,
                "detail": NEO4J_UNAVAILABLE_DETAIL,
                "nodes_deleted": 0,
                "relationships_deleted": 0,
            }
        try:
            summary = session.run("MATCH (n) DETACH DELETE n").consume()
            nodes_deleted = _counter(summary, "nodes_deleted")
            relationships_deleted = _counter(summary, "relationships_deleted")
            logger.warning(
                "Cleared Neo4j graph: %s nodes, %s relationships deleted",
                nodes_deleted,
                relationships_deleted,
            )
            return {
                "available": True,
                "success": True,
                "detail": (
                    f"Deleted {nodes_deleted} nodes and "
                    f"{relationships_deleted} relationships"
                ),
                "nodes_deleted": nodes_deleted,
                "relationships_deleted": relationships_deleted,
            }
        except Exception as exc:
            logger.exception("Could not clear the Neo4j graph")
            return {
                "available": True,
                "success": False,
                "detail": f"Could not clear the graph: {exc}",
                "nodes_deleted": 0,
                "relationships_deleted": 0,
            }
