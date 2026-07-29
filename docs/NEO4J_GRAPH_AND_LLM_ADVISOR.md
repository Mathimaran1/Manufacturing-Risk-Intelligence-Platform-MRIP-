# 🕸️ Neo4j Graph Network & AI Advisor Design Document

## 📌 1. Neo4j Graph Network Topology
MRIP maps relational database entities into a 4-Node, 3-Edge Neo4j Graph Network:

```cypher
(:Customer)-[:PLACED_ORDER]->(:SalesOrder)-[:HAS_PRODUCT]->(:Product)-[:REQUIRES_MATERIAL]->(:Material)-[:SUPPLIED_BY]->(:Supplier)
```

### Node Types:
1. `(:SalesOrder)`: `sales_order_id`, `customer_name`, `order_quantity`, `total_order_value`, `status`
2. `(:Product)`: `product_id`, `product_name`, `unit_price`
3. `(:Material)`: `material_id`, `material_name`, `shortage`, `lead_time`, `available_stock`
4. `(:Supplier)`: `supplier_id`, `supplier_name`, `trust_score`

---

## ⚡ 2. Cypher Critical Path Search Query
This Cypher query extracts the primary bottleneck material and delay days directly from Neo4j Aura Cloud:

```cypher
MATCH (so:SalesOrder {sales_order_id: $sales_order_id})-[:HAS_PRODUCT]->(p:Product)-[:REQUIRES_MATERIAL]->(m:Material)
WHERE m.shortage > 0
OPTIONAL MATCH (m)-[:SUPPLIED_BY]->(s:Supplier)
RETURN m.material_name AS RootCauseMaterial,
       m.lead_time AS OrderDelayDays,
       s.supplier_name AS SupplierName
ORDER BY m.lead_time DESC
LIMIT 1;
```

---

## 🤖 3. Groq Qwen 27B LLM Executive Advisor
The Graph Engine passes network facts into Groq LLM AI to format single-sentence executive explanations:

> **"Delivery to customer rithika for Order SO0205 (Microwave Oven) is delayed by 10 days because no Purchase Orders have been issued yet for 6 missing materials, with Steel Rod from supplier Apex Materials taking the longest."**

### Fallback Architecture:
If offline or if LLM API is unavailable, the pure Python fallback engine (`summarize_bottleneck_clean`) formats the explanation with 100% deterministic reliability.
