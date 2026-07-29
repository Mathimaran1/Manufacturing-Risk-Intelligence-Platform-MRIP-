"""Verification script for task 6.2 - shortage formula fix."""
import sys
sys.path.insert(0, '.')
from app.database import SessionLocal
from app.services.risk.root_cause_graph_engine import build_supply_chain_graph, analyze_root_cause
from sqlalchemy import text

db = SessionLocal()

# Find sales orders with purchase orders
result = db.execute(text("""
    SELECT DISTINCT po.sales_order_id, po.status
    FROM purchase_orders po
    WHERE po.sales_order_id IS NOT NULL
    LIMIT 10
"""))
rows = result.fetchall()
print("Sales orders with POs:")
for r in rows:
    print(f"  {r[0]} - PO status: {r[1]}")

if rows:
    so_id = rows[0][0]
    print(f"\n=== Testing build_supply_chain_graph for {so_id} ===")
    graph = build_supply_chain_graph(so_id, db)
    if graph:
        print(f"  Product: {graph['product_name']}")
        print(f"  Materials count: {len(graph['materials'])}")
        for m in graph['materials']:
            po_statuses = [po['status'] for po in m['purchase_orders']]
            print(f"    {m['material_name']}: shortage={m['shortage']}, "
                  f"reserved_stock={m['available_stock']}, "
                  f"total_needed={m['total_quantity_needed']}, "
                  f"PO_count={len(m['purchase_orders'])}, "
                  f"PO_statuses={po_statuses}")

        rca = analyze_root_cause(graph)
        print(f"\n  Root cause analysis:")
        print(f"    has_bottleneck: {rca['has_bottleneck']}")
        print(f"    delay_days: {rca['delay_days']}")

    # Test determinism - run twice
    print("\n=== Determinism check (run twice) ===")
    g1 = build_supply_chain_graph(so_id, db)
    g2 = build_supply_chain_graph(so_id, db)
    for m1, m2 in zip(g1['materials'], g2['materials']):
        assert m1['lead_time'] == m2['lead_time'], f"Non-deterministic lead_time for {m1['material_name']}"
        assert m1['top_supplier_name'] == m2['top_supplier_name'], f"Non-deterministic supplier for {m1['material_name']}"
    print("  PASS: Supplier selection is deterministic")

# Find a sales order WITHOUT POs for comparison
result2 = db.execute(text("""
    SELECT so.sales_order_id FROM sales_orders so
    WHERE so.sales_order_id NOT IN (
        SELECT DISTINCT sales_order_id FROM purchase_orders WHERE sales_order_id IS NOT NULL
    )
    LIMIT 3
"""))
rows2 = result2.fetchall()
if rows2:
    so_id2 = rows2[0][0]
    print(f"\n=== Testing order WITHOUT POs: {so_id2} ===")
    graph2 = build_supply_chain_graph(so_id2, db)
    if graph2:
        for m in graph2['materials']:
            print(f"    {m['material_name']}: shortage={m['shortage']}, "
                  f"reserved_stock={m['available_stock']}, "
                  f"total_needed={m['total_quantity_needed']}")
        has_shortage = any(m['shortage'] > 0 for m in graph2['materials'])
        print(f"  Has shortages (expected for no-PO order): {has_shortage}")

db.close()
print("\n=== VERIFICATION COMPLETE ===")
