# ─────────────────────────────────────────────────────────────────
# MRIP - Neo4j Read-Only Cypher Query Constants
#
# Every Cypher statement used by the graph analysis layer lives here as
# a module-level string constant. This module is text only: no logic, no
# session handling, no result shaping. Execution belongs to
# graph_query_service.run_query(), which owns the timeout, the retry,
# the cache and the metrics.
#
# Design rules enforced here:
#   * named parameters ONLY ($sales_order_id, $material_id,
#     $required_quantity, $exclude_supplier_id, $exclude_sales_order_id,
#     $closed_statuses, $open_po_statuses). There is no f-string, no
#     .format() and no % interpolation anywhere in this file — a value
#     can never reach Cypher as text, which is the injection guard
#   * labels and relationship types are NOT re-declared: they are
#     imported from graph_sync so the query text and the sync
#     projection can never drift apart
#   * no gds.* and no apoc.* procedures — Neo4j Aura Free has neither,
#     so every traversal is plain Cypher (see design.md, "Scope
#     decisions"). Relationship degree substitutes for centrality
#   * variable-length path bounds are literals. Cypher does not accept
#     a parameter for a variable-length upper bound, so
#     VISUALIZATION_SUBGRAPH uses *1..4 and never $depth
#
# Satisfies Requirements 4.1, 4.2, 4.4 (root cause, blast radius,
# alternative suppliers, sole-source risk, supplier failure), 5.1
# (dependency path traversal), 6.2 (queries hit the constrained node
# keys, which carry the backing indexes) and 7.1, 7.2, 7.3
# (visualization node list, edge list and layout hints).
# ─────────────────────────────────────────────────────────────────

from typing import Dict, List

# Label / relationship vocabulary — reused, never re-declared. Imported
# for documentation and for the validation harness (task 1.2), which
# checks that the relationship types named in the query text below are
# exactly the ones graph_sync projects.
from app.services.graph.graph_sync import (
    NODE_KEY_BY_LABEL,
    NODE_LABELS,
    RELATIONSHIP_SPECS,
    RELATIONSHIP_TYPES,
)

__all__ = [
    "CLOSED_SALES_ORDER_STATUSES",
    "OPEN_PURCHASE_ORDER_STATUSES",
    "ROOT_CAUSE_TRACE",
    "BLAST_RADIUS",
    "ALTERNATIVE_SUPPLIERS",
    "SOLE_SOURCE_RISK",
    "MATERIALS_WITHOUT_SUPPLIER",
    "SUPPLIER_FAILURE_SIMULATION",
    "VISUALIZATION_SUBGRAPH",
    "NODE_DEGREE",
    "NODE_LABELS",
    "NODE_KEY_BY_LABEL",
    "RELATIONSHIP_TYPES",
    "RELATIONSHIP_SPECS",
    "QUERIES",
]


# ── Shared status lists ───────────────────────────────────────────
# Passed as $closed_statuses / $open_po_statuses. They are parameters,
# not interpolated literals, so the query text stays constant and the
# planner can reuse its compiled plan.

# A sales order in one of these states can no longer be disrupted, so it
# is excluded from blast radius, sole-source and failure-simulation
# exposure counts.
CLOSED_SALES_ORDER_STATUSES: List[str] = ["Delivered", "Completed", "Cancelled"]

# A purchase order in one of these states is still in flight and is
# therefore at risk if its supplier fails.
OPEN_PURCHASE_ORDER_STATUSES: List[str] = ["Pending", "Accepted", "Counter Proposed"]


# ── Root cause trace (Requirements 4.1, 4.2, 4.5, 5.1) ────────────
# One round trip replaces the nested per-material / per-PO / per-supplier
# loops in root_cause_graph_engine.build_supply_chain_graph.
# Shortage arithmetic is the canonical one:
#   needed  = REQUIRES.quantity_required * ORDERS.order_quantity
#   covered = Material.reserved_stock + SUM(PROCURES.quantity) over
#             non-Rejected POs that FULFILL this sales order
# Delay days and the human-readable summary are derived in Python.
ROOT_CAUSE_TRACE = """
// $sales_order_id
MATCH (so:SalesOrder {sales_order_id: $sales_order_id})-[ord:ORDERS]->(p:Product)
MATCH (p)-[req:REQUIRES]->(m:Material)
WITH so, p, m,
     req.quantity_required * ord.order_quantity AS needed,
     coalesce(m.reserved_stock, 0)              AS reserved

// Purchase orders raised against this sales order that procure this material
OPTIONAL MATCH (po:PurchaseOrder)-[:FULFILLS]->(so)
OPTIONAL MATCH (po)-[proc:PROCURES]->(m)
OPTIONAL MATCH (po)-[:ISSUED_TO]->(po_supplier:Supplier)
WITH so, p, m, needed, reserved,
     collect(DISTINCT CASE WHEN proc IS NULL THEN NULL ELSE {
         purchase_order_id:      po.purchase_order_id,
         status:                 po.status,
         quantity:               proc.quantity,
         expected_delivery_date: po.expected_delivery_date,
         proposed_delivery_date: po.proposed_delivery_date,
         notes:                  coalesce(po.counter_proposal_notes, po.rejection_reason),
         supplier_id:            po_supplier.supplier_id,
         supplier_name:          po_supplier.supplier_name,
         supplier_trust_score:   po_supplier.trust_score
     } END) AS purchase_orders

// Coverage from active (non-rejected) purchase orders
WITH so, p, m, needed, reserved, purchase_orders,
     reduce(total = 0,
            r IN [x IN purchase_orders WHERE x.status <> 'Rejected'] |
            total + coalesce(r.quantity, 0)) AS po_covered
WITH so, p, m, needed, reserved, purchase_orders, po_covered,
     needed - (reserved + po_covered) AS shortage
WHERE shortage > 0

// Responsible supplier for the material: lowest lead time, then price, then id.
// OPTIONAL MATCH keeps materials that have no supplier at all.
CALL {
    WITH m
    OPTIONAL MATCH (s:Supplier)-[sup:SUPPLIES]->(m)
    RETURN s.supplier_id   AS primary_supplier_id,
           s.supplier_name AS primary_supplier_name,
           sup.lead_time   AS lead_time,
           sup.unit_price  AS unit_price
    ORDER BY sup.lead_time ASC, sup.unit_price ASC, s.supplier_id ASC
    LIMIT 1
}

RETURN so.sales_order_id           AS sales_order_id,
       so.customer_name            AS customer_name,
       so.status                   AS sales_order_status,
       so.required_delivery_date   AS required_delivery_date,
       p.product_id                AS product_id,
       p.product_name              AS product_name,
       m.material_id               AS material_id,
       m.material_name             AS material_name,
       needed                      AS total_quantity_needed,
       reserved                    AS reserved_stock,
       po_covered                  AS po_covered_quantity,
       shortage                    AS shortage,
       coalesce(lead_time, 7)      AS lead_time,
       primary_supplier_id         AS primary_supplier_id,
       coalesce(primary_supplier_name, 'Vendor') AS primary_supplier_name,
       unit_price                  AS primary_unit_price,
       purchase_orders             AS purchase_orders,
       size(purchase_orders) = 0   AS no_purchase_order_raised
ORDER BY shortage DESC, m.material_id ASC
"""


# ── Blast radius (Requirements 4.3, 4.6) ──────────────────────────
# Other open sales orders that depend on a material now known to be short.
# $exclude_sales_order_id is nullable: pass None to keep every order.
BLAST_RADIUS = """
// $material_id, $exclude_sales_order_id (nullable), $closed_statuses
MATCH (m:Material {material_id: $material_id})<-[req:REQUIRES]-(p:Product)
MATCH (p)<-[ord:ORDERS]-(so:SalesOrder)
WHERE NOT so.status IN $closed_statuses
  AND ($exclude_sales_order_id IS NULL OR so.sales_order_id <> $exclude_sales_order_id)
WITH m, p, so, ord,
     req.quantity_required * ord.order_quantity AS exposed_quantity,
     coalesce(p.unit_price, 0.0) * ord.order_quantity AS order_value
RETURN so.sales_order_id         AS sales_order_id,
       so.customer_name          AS customer_name,
       so.status                 AS status,
       so.required_delivery_date AS required_delivery_date,
       p.product_id              AS product_id,
       p.product_name            AS product_name,
       exposed_quantity          AS exposed_quantity,
       order_value               AS order_value_at_risk
ORDER BY order_value_at_risk DESC, exposed_quantity DESC, so.sales_order_id ASC
"""


# ── Alternative supplier discovery (Requirements 3.7, 4.4) ────────
# Mirrors business_process.recommend_suppliers:
#   0.4 * price_score + 0.3 * lead_time_score + 0.3 * trust_score
# The minima are taken across ALL active suppliers of the material
# BEFORE the capacity filter, so scores stay comparable between calls
# with different $required_quantity values.
#
# toFloat(min_lead) is load-bearing: lead_time is stored as an integer
# and integer division would silently truncate the lead-time component
# of the score to 0 or 1.
ALTERNATIVE_SUPPLIERS = """
// $material_id, $required_quantity, $exclude_supplier_id (nullable)
MATCH (s:Supplier)-[sup:SUPPLIES]->(m:Material {material_id: $material_id})
WHERE s.status = 'Active'

// Capacity already committed to this material on non-rejected purchase orders
CALL {
    WITH s, m
    OPTIONAL MATCH (po:PurchaseOrder)-[:ISSUED_TO]->(s)
    WHERE po.status <> 'Rejected'
    OPTIONAL MATCH (po)-[proc:PROCURES]->(m)
    RETURN sum(coalesce(proc.quantity, 0)) AS used_capacity
}
WITH s, sup, used_capacity,
     coalesce(sup.unit_price, 1.0)        AS unit_price,
     coalesce(sup.lead_time, 1)           AS lead_time,
     coalesce(s.trust_score, 100.0)       AS trust_score,
     coalesce(sup.maximum_capacity, 1000) AS total_capacity

// Minima across every active supplier of the material, before capacity filtering
WITH collect({
         supplier_id:    s.supplier_id,
         supplier_name:  s.supplier_name,
         unit_price:     unit_price,
         lead_time:      lead_time,
         trust_score:    trust_score,
         total_capacity: total_capacity,
         used_capacity:  used_capacity,
         remaining_capacity:
             CASE WHEN total_capacity - used_capacity > 0
                  THEN total_capacity - used_capacity ELSE 0 END
     }) AS candidates,
     min(unit_price) AS min_price,
     min(lead_time)  AS min_lead

UNWIND candidates AS c
WITH c, min_price, min_lead
WHERE c.remaining_capacity >= $required_quantity
  AND ($exclude_supplier_id IS NULL OR c.supplier_id <> $exclude_supplier_id)
RETURN c.supplier_id        AS supplier_id,
       c.supplier_name      AS supplier_name,
       c.unit_price         AS unit_price,
       c.lead_time          AS lead_time,
       c.trust_score        AS trust_score,
       c.total_capacity     AS total_capacity,
       c.used_capacity      AS used_capacity,
       c.remaining_capacity AS maximum_capacity,
       round(0.4 * (min_price / c.unit_price)
           + 0.3 * (toFloat(min_lead) / c.lead_time)
           + 0.3 * (c.trust_score / 100.0), 3) AS score
ORDER BY score DESC, c.supplier_id ASC
"""


# ── Sole-source risk (Requirements 4.3, 4.4) ──────────────────────
# Materials supplied by exactly one supplier, with the downstream
# exposure that makes the single point of failure expensive.
SOLE_SOURCE_RISK = """
// $closed_statuses
MATCH (s:Supplier)-[sup:SUPPLIES]->(m:Material)
WITH m, collect({
         supplier_id:   s.supplier_id,
         supplier_name: s.supplier_name,
         status:        s.status,
         trust_score:   s.trust_score,
         lead_time:     sup.lead_time,
         unit_price:    sup.unit_price
     }) AS suppliers
WHERE size(suppliers) = 1
OPTIONAL MATCH (m)<-[:REQUIRES]-(p:Product)<-[:ORDERS]-(so:SalesOrder)
WHERE NOT so.status IN $closed_statuses
RETURN m.material_id        AS material_id,
       m.material_name      AS material_name,
       m.category           AS category,
       m.available_stock    AS available_stock,
       m.safety_stock       AS safety_stock,
       suppliers[0]         AS sole_supplier,
       count(DISTINCT p)    AS dependent_product_count,
       count(DISTINCT so)   AS exposed_open_order_count
ORDER BY exposed_open_order_count DESC, dependent_product_count DESC, m.material_id ASC
"""


# Companion to SOLE_SOURCE_RISK: the sharper case of a material with no
# supplier at all, which the query above structurally cannot see because
# its first MATCH requires a SUPPLIES edge.
MATERIALS_WITHOUT_SUPPLIER = """
MATCH (m:Material)
WHERE NOT (m)<-[:SUPPLIES]-(:Supplier)
RETURN m.material_id AS material_id, m.material_name AS material_name, m.category AS category
ORDER BY m.material_id ASC
"""


# ── Supplier failure simulation (Requirements 4.4, 4.6) ───────────
# Reverse traversal from a supplier to everything downstream of it.
SUPPLIER_FAILURE_SIMULATION = """
// $supplier_id, $closed_statuses, $open_po_statuses
MATCH (s:Supplier {supplier_id: $supplier_id})-[sup:SUPPLIES]->(m:Material)

CALL {
    WITH s, m
    MATCH (alt:Supplier)-[:SUPPLIES]->(m)
    WHERE alt.status = 'Active' AND alt.supplier_id <> s.supplier_id
    RETURN count(alt) AS alternative_supplier_count
}

OPTIONAL MATCH (m)<-[:REQUIRES]-(p:Product)<-[:ORDERS]-(so:SalesOrder)
WHERE NOT so.status IN $closed_statuses

OPTIONAL MATCH (po:PurchaseOrder)-[:ISSUED_TO]->(s)
WHERE po.status IN $open_po_statuses AND (po)-[:PROCURES]->(m)

RETURN m.material_id                  AS material_id,
       m.material_name                AS material_name,
       sup.lead_time                  AS lead_time,
       alternative_supplier_count     AS alternative_supplier_count,
       alternative_supplier_count = 0 AS is_single_sourced,
       collect(DISTINCT so.sales_order_id)      AS affected_sales_orders,
       collect(DISTINCT po.purchase_order_id)   AS open_purchase_orders
ORDER BY is_single_sourced DESC,
         size(collect(DISTINCT so.sales_order_id)) DESC,
         m.material_id ASC
"""


# ── Visualization payload (Requirements 7.1, 7.2, 7.3, 7.5) ───────
# Undirected traversal bounded at four hops, which is enough to reach
#   SalesOrder -> Product -> Material -> Supplier  and
#   SalesOrder <- PurchaseOrder -> Material
# The *1..4 bound is a LITERAL on purpose: Cypher does not accept a
# parameter for a variable-length upper bound, so it can never be $depth.
# degree: size([(n)--() | 1]) is the plain-Cypher stand-in for the
# centrality layout hint of Requirement 7.5 (no GDS on Aura Free).
VISUALIZATION_SUBGRAPH = """
// $sales_order_id
MATCH path = (so:SalesOrder {sales_order_id: $sales_order_id})
             -[:ORDERS|REQUIRES|SUPPLIES|PROCURES|FULFILLS|ISSUED_TO*1..4]-(reached)
WITH collect(path) AS paths
UNWIND paths AS path
UNWIND nodes(path) AS n
WITH paths, collect(DISTINCT n) AS graph_nodes
UNWIND paths AS path
UNWIND relationships(path) AS r
WITH graph_nodes, collect(DISTINCT r) AS graph_edges
RETURN [n IN graph_nodes | {
           id: coalesce(n.sales_order_id, n.product_id, n.material_id,
                        n.supplier_id, n.purchase_order_id),
           type: head(labels(n)),
           label: coalesce(n.material_name, n.product_name, n.supplier_name,
                           n.customer_name, n.purchase_order_id),
           degree: size([(n)--() | 1]),
           properties: properties(n)
       }] AS nodes,
       [r IN graph_edges | {
           type: type(r),
           source: coalesce(startNode(r).sales_order_id, startNode(r).product_id,
                            startNode(r).material_id, startNode(r).supplier_id,
                            startNode(r).purchase_order_id),
           target: coalesce(endNode(r).sales_order_id, endNode(r).product_id,
                            endNode(r).material_id, endNode(r).supplier_id,
                            endNode(r).purchase_order_id),
           properties: properties(r)
       }] AS edges
"""


# ── Node degree layout hint (Requirements 4.5, 7.5) ───────────────
# Standalone helper for the same degree measure VISUALIZATION_SUBGRAPH
# computes inline, for the case where only one material's connectivity
# is needed (ranking a bottleneck by downstream reach). Matches on the
# constrained material_id key, so the lookup is index-backed
# (Requirement 6.2).
NODE_DEGREE = """
// $material_id
MATCH (n:Material {material_id: $material_id})
RETURN n.material_id      AS node_id,
       head(labels(n))    AS type,
       size([(n)--() | 1]) AS degree
"""


# Query name → text. Used by the validation harness (task 1.2) and by
# graph_query_service for metric labelling; it is data, not execution.
QUERIES: Dict[str, str] = {
    "root_cause_trace": ROOT_CAUSE_TRACE,
    "blast_radius": BLAST_RADIUS,
    "alternative_suppliers": ALTERNATIVE_SUPPLIERS,
    "sole_source_risk": SOLE_SOURCE_RISK,
    "materials_without_supplier": MATERIALS_WITHOUT_SUPPLIER,
    "supplier_failure_simulation": SUPPLIER_FAILURE_SIMULATION,
    "visualization_subgraph": VISUALIZATION_SUBGRAPH,
    "node_degree": NODE_DEGREE,
}
