"""
==============================================================================
MRIP - Neo4j Aura Cloud Graph Database Integration Service
Purpose: Connects to Neo4j Aura Cloud Graph Database, syncs Supply Chain Graph
         network nodes & relationships, and runs Cypher graph queries for
         Root Cause Bottleneck Analysis!
==============================================================================
"""

from typing import Dict, Any, List, Optional
import logging
from app.config import get_settings

logger = logging.getLogger(__name__)

# Lazy import of neo4j driver
_driver = None


def get_neo4j_driver():
    """
    Creates or returns a singleton Neo4j driver connection.
    Uses settings from application configuration (loaded from .env).
    """
    global _driver
    if _driver is not None:
        return _driver

    settings = get_settings()
    if not settings.NEO4J_ENABLED or not settings.NEO4J_PASSWORD:
        logger.info("[Neo4j] NEO4J_PASSWORD not set or NEO4J_ENABLED=False. Offline mode active.")
        return None

    from neo4j import GraphDatabase

    base_uri = settings.NEO4J_URI
    password = settings.NEO4J_PASSWORD
    users = [settings.NEO4J_USER, "neo4j"] if settings.NEO4J_USER and settings.NEO4J_USER != "neo4j" else ["neo4j", settings.NEO4J_USER]

    # Generate protocol variations if needed
    uris_to_try = [base_uri]
    if "neo4j+s://" in base_uri:
        uris_to_try.append(base_uri.replace("neo4j+s://", "neo4j+ssc://"))
        uris_to_try.append(base_uri.replace("neo4j+s://", "bolt+s://"))

    for uri in uris_to_try:
        for u in users:
            if not u:
                continue
            try:
                drv = GraphDatabase.driver(uri, auth=(u, password))
                drv.verify_connectivity()
                _driver = drv
                logger.info(f"[Neo4j] Driver connected to URI: {uri} (User: {u})")
                return _driver
            except Exception:
                pass

    logger.warning("[Neo4j] Could not establish connection across URI/user protocols.")
    return None


def verify_neo4j_connection() -> Dict[str, Any]:
    """
    Verifies working connectivity with the Neo4j Aura Cloud database.
    Tests protocol variations (neo4j+s, neo4j+ssc, bolt+s) and users.
    """
    settings = get_settings()
    if not settings.NEO4J_ENABLED or not settings.NEO4J_PASSWORD:
        return {
            "status": "offline",
            "connected": False,
            "message": "Neo4j driver is offline (Set NEO4J_PASSWORD in .env to connect to Aura Cloud)."
        }

    from neo4j import GraphDatabase
    base_uri = settings.NEO4J_URI
    password = settings.NEO4J_PASSWORD
    users = [settings.NEO4J_USER, "neo4j"] if settings.NEO4J_USER and settings.NEO4J_USER != "neo4j" else ["neo4j", settings.NEO4J_USER]

    uris_to_try = [base_uri]
    if "neo4j+s://" in base_uri:
        uris_to_try.append(base_uri.replace("neo4j+s://", "neo4j+ssc://"))
        uris_to_try.append(base_uri.replace("neo4j+s://", "bolt+s://"))

    last_error = None
    for uri in uris_to_try:
        for u in users:
            if not u:
                continue
            try:
                temp_driver = GraphDatabase.driver(uri, auth=(u, password))
                temp_driver.verify_connectivity()
                temp_driver.close()
                return {
                    "status": "connected",
                    "connected": True,
                    "uri": uri,
                    "user": u,
                    "database": settings.NEO4J_DATABASE,
                    "message": f"Successfully connected to Neo4j Aura Cloud Database! (URI: {uri}, User: {u})"
                }
            except Exception as e:
                last_error = e

    return {
        "status": "error",
        "connected": False,
        "message": f"Neo4j connection test failed: {last_error}"
    }


def sync_supply_chain_to_neo4j(graph_dict: Dict[str, Any]) -> bool:
    """
    Syncs a Supply Chain Graph (from build_supply_chain_graph) into Neo4j Aura Cloud.
    Creates Cypher nodes for SalesOrder, Product, Material, Supplier, and relationships.
    """
    driver = get_neo4j_driver()
    if not driver or not graph_dict:
        return False

    so_id = graph_dict.get("sales_order_id")
    if not so_id:
        return False

    settings = get_settings()
    db_name = settings.NEO4J_DATABASE or "neo4j"

    cypher_query = """
    MERGE (so:SalesOrder {sales_order_id: $so_id})
    SET so.customer_name = $customer_name,
        so.product_name = $product_name,
        so.order_quantity = $order_quantity,
        so.total_order_value = $total_order_value,
        so.status = $status

    MERGE (p:Product {product_id: $product_id})
    SET p.product_name = $product_name

    MERGE (so)-[:HAS_PRODUCT]->(p)

    WITH p, $materials AS materials
    UNWIND materials AS mat
    MERGE (m:Material {material_id: mat.material_id})
    SET m.material_name = mat.material_name,
        m.shortage = mat.shortage,
        m.lead_time = mat.lead_time,
        m.available_stock = mat.available_stock

    MERGE (p)-[:REQUIRES_MATERIAL]->(m)

    FOREACH (sup_name IN CASE WHEN mat.top_supplier_name IS NOT NULL THEN [mat.top_supplier_name] ELSE [] END |
        MERGE (s:Supplier {supplier_name: sup_name})
        MERGE (m)-[:SUPPLIED_BY]->(s)
    )
    """

    try:
        with driver.session(database=db_name) as session:
            session.run(
                cypher_query,
                so_id=graph_dict.get("sales_order_id"),
                customer_name=graph_dict.get("customer_name", "Valued Customer"),
                product_id=graph_dict.get("product_id", "PRD000"),
                product_name=graph_dict.get("product_name", "Product"),
                order_quantity=graph_dict.get("order_quantity", 1),
                total_order_value=graph_dict.get("total_order_value", 0.0),
                status=graph_dict.get("status", "Pending"),
                materials=graph_dict.get("materials", [])
            )
        logger.info(f"[Neo4j] Synced Sales Order '{so_id}' to Neo4j Aura Cloud.")
        return True
    except Exception as e:
        logger.warning(f"[Neo4j] Cypher sync error for '{so_id}': {e}")
        return False


def query_root_cause_from_neo4j(sales_order_id: str) -> List[Dict[str, Any]]:
    """
    Queries Neo4j Aura Cloud using Cypher graph traversal to find all material bottlenecks
    and their lead times for a specific Sales Order.
    """
    driver = get_neo4j_driver()
    if not driver:
        return []

    settings = get_settings()
    db_name = settings.NEO4J_DATABASE or "neo4j"

    cypher_query = """
    MATCH (so:SalesOrder {sales_order_id: $sales_order_id})-[:HAS_PRODUCT]->(p:Product)-[:REQUIRES_MATERIAL]->(m:Material)
    WHERE m.shortage > 0
    OPTIONAL MATCH (m)-[:SUPPLIED_BY]->(s:Supplier)
    RETURN m.material_id AS material_id,
           m.material_name AS material_name,
           m.shortage AS shortage,
           m.lead_time AS lead_time,
           s.supplier_name AS supplier_name
    ORDER BY m.lead_time DESC
    """

    results = []
    try:
        with driver.session(database=db_name) as session:
            records = session.run(cypher_query, sales_order_id=sales_order_id)
            for record in records:
                results.append({
                    "material_id": record["material_id"],
                    "material_name": record["material_name"],
                    "shortage": record["shortage"],
                    "lead_time": record["lead_time"],
                    "supplier_name": record["supplier_name"] or "Vendor"
                })
        logger.info(f"[Neo4j] Cypher query returned {len(results)} bottleneck nodes for '{sales_order_id}'.")
        return results
    except Exception as e:
        logger.warning(f"[Neo4j] Cypher query error for '{sales_order_id}': {e}")
        return []
