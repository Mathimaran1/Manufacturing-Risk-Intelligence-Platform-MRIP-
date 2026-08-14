# ==============================================================================
# MRIP - Supply Chain Graph & Root Cause Analysis Engine (Pure Python/SQL)
# Purpose: Builds a supply chain network dependency graph for a sales order,
#          traverses the graph nodes to pinpoint exact bottleneck causes,
#          and formats clear human explanations using 100% offline Python logic!
# ==============================================================================

from typing import Dict, Any, List
from datetime import datetime, date
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.models import (
    SalesOrder, Product, BOM, Inventory, PurchaseOrder,
    PurchaseOrderItem, Supplier, SupplierMaterial
)
from app.services.business.business_process import _reserved_for_order



def _parse_date(date_value: Any) -> date:
    """Helper function to safely convert string or date object into datetime.date."""
    if isinstance(date_value, date):
        return date_value
    if isinstance(date_value, str):
        try:
            return datetime.strptime(date_value, "%Y-%m-%d").date()
        except ValueError:
            pass
    return None


from app.services.risk.groq_llm_adapter import call_groq_llm


def summarize_bottleneck_clean(
    sales_order_id: str,
    raw_bottleneck: str,
    delay_days: int,
    product_name: str = "",
    primary_material: str = "",
    customer_name: str = "",
    supplier_name: str = "",
    missing_count: int = 1,
    unissued_po_count: int = 0
) -> str:
    """
    Summarizes raw technical supply chain bottlenecks into a clean, simple, beginner-friendly
    explanation string using pure Python logic (100% offline fallback).
    """
    if not raw_bottleneck or "Optimal Supply Chain Flow" in raw_bottleneck:
        return "Optimal Supply Chain Flow: All materials are in warehouse stock and production is on schedule."

    cust_str = f" to customer '{customer_name}'" if customer_name else ""
    prod_str = f" ({product_name})" if product_name else ""
    sup_str = f" from supplier '{supplier_name}'" if supplier_name else ""

    if unissued_po_count > 0:
        if missing_count > 1:
            return f"Delivery{cust_str} for Order {sales_order_id}{prod_str} is delayed by {delay_days} days because no Purchase Orders have been issued yet for {missing_count} missing materials, with '{primary_material}'{sup_str} taking the longest."
        return f"Delivery{cust_str} for Order {sales_order_id}{prod_str} is delayed by {delay_days} days because no Purchase Order has been issued yet for '{primary_material}'{sup_str}."

    if missing_count > 1:
        return f"Delivery{cust_str} for Order {sales_order_id}{prod_str} is delayed by {delay_days} days due to supplier delays across {missing_count} Purchase Orders, with '{primary_material}'{sup_str} taking the longest."

    return f"Delivery{cust_str} for Order {sales_order_id}{prod_str} is delayed by {delay_days} days because supplier '{supplier_name}' delayed the Purchase Order for '{primary_material}'."


def summarize_bottleneck_with_ai(
    sales_order_id: str,
    raw_bottleneck: str,
    delay_days: int,
    product_name: str = "",
    primary_material: str = "",
    customer_name: str = "",
    supplier_name: str = "",
    missing_count: int = 1,
    unissued_po_count: int = 0
) -> str:
    """
    Uses Groq LLM AI (Qwen model) to generate a simple, beginner-friendly explanation
    clearly stating whether Purchase Orders have been issued yet or if the delay is caused by an issued PO.
    """
    if not raw_bottleneck or "Optimal Supply Chain Flow" in raw_bottleneck:
        return "Optimal Supply Chain Flow: All materials are in warehouse stock and production is on schedule."

    po_status_context = (
        f"NO Purchase Orders have been issued yet for {unissued_po_count} missing materials. Admin needs to issue POs."
        if unissued_po_count > 0
        else "Purchase Orders were issued, but suppliers have counter-proposed or delayed delivery."
    )

    system_prompt = (
        "You are an AI Supply Chain Advisor.\n"
        "Instructions:\n"
        "Explain why the order is delayed in 1 short, clear sentence.\n"
        "State the Customer Name receiving the delivery.\n"
        "Crucially: If no Purchase Orders have been issued yet, explicitly state that 'no Purchase Orders have been issued yet'.\n"
        "Mention the main bottleneck material taking the longest and its primary supplier.\n"
        "Example format (No PO issued): 'Delivery to customer rithika for Order SO0205 (Microwave Oven) is delayed by 10 days because no Purchase Orders have been issued yet for 6 missing materials, with Steel Rod from supplier Apex Materials taking the longest.'\n"
        "Example format (PO issued but delayed): 'Delivery to customer rithika for Order SO0205 (Microwave Oven) is delayed by 5 days because supplier Apex Materials counter-proposed extra delivery days for Steel Rod.'"
    )

    user_prompt = (
        f"Sales Order ID: {sales_order_id}\n"
        f"Product Name: {product_name or 'Finished Product'}\n"
        f"Customer Waiting for Delivery: {customer_name or 'Valued Customer'}\n"
        f"PO Status Context: {po_status_context}\n"
        f"Unissued PO Count: {unissued_po_count}\n"
        f"Total Missing Materials Count: {missing_count}\n"
        f"Primary Bottleneck Material (Longest Delay): {primary_material or 'Raw Material'}\n"
        f"Primary Supplier: {supplier_name or 'Vendor'}\n"
        f"Calculated Order Delay: {delay_days} days\n\n"
        f"Write 1 clear sentence explicitly following the instructions and context."
    )

    ai_response = call_groq_llm(system_prompt=system_prompt, user_question=user_prompt)
    if ai_response and len(ai_response.strip()) > 10:
        return ai_response.strip()

    return summarize_bottleneck_clean(
        sales_order_id=sales_order_id,
        raw_bottleneck=raw_bottleneck,
        delay_days=delay_days,
        product_name=product_name,
        primary_material=primary_material,
        customer_name=customer_name,
        supplier_name=supplier_name,
        missing_count=missing_count,
        unissued_po_count=unissued_po_count
    )


def build_supply_chain_graph(sales_order_id: str, db: Session) -> Dict[str, Any]:
    """
    Constructs a Supply Chain Dependency Graph for a specific sales order:
    Sales Order ➔ Finished Product ➔ Bill of Materials (BOM) ➔ Inventory & Purchase Orders ➔ Suppliers
    """
    sales_order = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == sales_order_id))
    if not sales_order:
        return {}

    product = db.scalar(select(Product).where(Product.product_id == sales_order.product_id))
    bom_items = db.scalars(select(BOM).where(BOM.product_id == sales_order.product_id)).all()

    materials_graph = []

    # Once an order has left Pending/Pending Supplier, process_sales_order_logic
    # already secured everything it needed to get there — re-flagging a
    # "shortage" against it here would just be re-litigating history using
    # today's unrelated inventory movements. Only orders still actively
    # gathering materials should be scored on material shortage.
    order_still_sourcing = sales_order.status in ("Pending", "Pending Supplier")

    for bom in bom_items:
        inventory = db.scalar(select(Inventory).where(Inventory.material_id == bom.material_id))
        total_needed = bom.quantity_required * sales_order.order_quantity
        # This order's own claim against the shared material pool — not
        # Inventory.reserved_stock, which is a running total shared across
        # every order ever processed and can't say who a unit belongs to.
        reserved_stock = _reserved_for_order(db, sales_order_id, bom.material_id) if order_still_sourcing else total_needed

        # Supplier selection: deterministic via select_primary_supplier
        from app.services.graph.graph_root_cause import select_primary_supplier

        supplier_materials_all = db.scalars(
            select(SupplierMaterial).where(SupplierMaterial.material_id == bom.material_id)
        ).all()
        candidates = [
            {"supplier_id": sm.supplier_id, "supplier_name": sm.supplier_name or "Vendor",
             "lead_time": sm.lead_time, "unit_price": float(sm.unit_price) if sm.unit_price else None}
            for sm in supplier_materials_all
        ]
        primary = select_primary_supplier(candidates)
        lead_time = primary["lead_time"] if primary and primary.get("lead_time") else 7
        top_supplier_name = primary["supplier_name"] if primary else "Vendor"

        po_items = db.scalars(
            select(PurchaseOrderItem)
            .join(PurchaseOrder, PurchaseOrderItem.purchase_order_id == PurchaseOrder.purchase_order_id)
            .where(
                PurchaseOrderItem.material_id == bom.material_id,
                PurchaseOrder.sales_order_id == sales_order_id
            )
        ).all()

        purchase_orders_list = []
        po_covered_qty = 0
        for poi in po_items:
            po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == poi.purchase_order_id))
            if po:
                supplier = db.scalar(select(Supplier).where(Supplier.supplier_id == po.supplier_id))
                note_text = getattr(po, "counter_proposal_notes", None) or getattr(po, "rejection_reason", None)

                # Count still-in-flight PO quantities toward coverage — Accepted
                # POs are excluded because receive_purchase_order_stock() already
                # folded their quantity into this order's ledger claim above;
                # counting them here too would double-count the same units.
                if po.status not in ('Rejected', 'Accepted'):
                    po_covered_qty += poi.quantity
                
                purchase_orders_list.append({
                    "purchase_order_id": po.purchase_order_id,
                    "supplier_id": po.supplier_id,
                    "supplier_name": po.supplier_name,
                    "status": po.status,
                    "notes": note_text,
                    "order_date": str(po.order_date),
                    "expected_delivery_date": str(po.expected_delivery_date),
                    "proposed_delivery_date": str(po.proposed_delivery_date) if po.proposed_delivery_date else None,
                    "proposed_quantity": po.proposed_quantity,
                    "supplier_trust_score": supplier.trust_score if supplier else 100.0
                })

        # Canonical shortage formula (aligned with business_process.process_sales_order_logic
        # — see design.md task 6.2):
        #   covered = this order's own ledgered claim + SUM(non-Rejected PO quantities)
        #   shortage = max(0, total_needed - covered)
        # reserved_stock here is per-order (via _reserved_for_order), not
        # Inventory.reserved_stock's cross-order running total — see that
        # function's docstring for why the distinction matters.
        shortage = max(0, total_needed - (reserved_stock + po_covered_qty))

        materials_graph.append({
            "material_id": bom.material_id,
            "material_name": bom.material_name,
            "quantity_required_per_unit": bom.quantity_required,
            "total_quantity_needed": total_needed,
            "available_stock": reserved_stock,
            "shortage": shortage,
            "lead_time": lead_time,
            "top_supplier_name": top_supplier_name,
            "purchase_orders": purchase_orders_list
        })

    graph_dict = {
        "sales_order_id": sales_order.sales_order_id,
        "customer_name": sales_order.customer_name or "Valued Customer",
        "product_id": sales_order.product_id,
        "product_name": sales_order.product_name,
        "order_quantity": sales_order.order_quantity,
        "unit_price": float(product.unit_price) if product else 100.0,
        "total_order_value": float(product.unit_price * sales_order.order_quantity) if product else 100.0,
        "status": sales_order.status,
        "required_delivery_date": str(sales_order.required_delivery_date),
        "materials": materials_graph
    }

    # Neo4j graph sync is handled separately by graph_sync.sync_all()
    # and is not triggered per-order. See design.md.

    return graph_dict


def analyze_root_cause(graph: Dict[str, Any]) -> Dict[str, Any]:
    """
    Traverses the supply chain graph nodes to identify the exact root bottleneck cause,
    identifying whether POs have been issued or not, total missing materials, and primary bottleneck.
    """
    if not graph:
        return {"root_cause": "Order not found", "delay_days": 0, "has_bottleneck": False}

    root_causes_list = []
    maximum_delay = 0
    primary_bottleneck_material = None
    primary_supplier_name = "Vendor"
    missing_materials_count = 0
    unissued_po_count = 0

    for material in graph.get("materials", []):
        material_lead_time = material.get("lead_time", 7)
        shortage = material.get("shortage", 0)
        sup_name = material.get("top_supplier_name", "Vendor")

        if shortage > 0:
            if not material["purchase_orders"]:
                missing_materials_count += 1
                unissued_po_count += 1
                delay = material_lead_time
                root_causes_list.append(
                    f"Inventory Shortage: Material '{material['material_name']}' is short by {shortage} units and no Purchase Order has been issued (Est. lead time delay: {delay} days)."
                )
                if delay > maximum_delay or primary_bottleneck_material is None:
                    maximum_delay = delay
                    primary_bottleneck_material = material["material_name"]
                    primary_supplier_name = sup_name
            else:
                for po in material["purchase_orders"]:
                    expected_date = _parse_date(po.get("expected_delivery_date"))
                    proposed_date = _parse_date(po.get("proposed_delivery_date"))
                    po_sup = po.get("supplier_name", sup_name)

                    if po["status"] in ["Counter Proposed", "Accepted", "Pending"]:
                        note_text = f" (Reason: \"{po['notes']}\")" if po.get("notes") else ""
                        
                        if proposed_date and expected_date and proposed_date > expected_date:
                            calculated_delay = (proposed_date - expected_date).days
                        elif po.get("notes") and ("machine" in str(po.get("notes")).lower() or "extra" in str(po.get("notes")).lower()):
                            calculated_delay = 5
                        else:
                            calculated_delay = 0

                        if po["status"] == "Counter Proposed" or calculated_delay > 0:
                            missing_materials_count += 1
                            delay = max(3, calculated_delay)
                            root_causes_list.append(
                                f"Supplier Counter Proposal Delay: Supplier '{po_sup}' counter-proposed a new timeline for PO '{po['purchase_order_id']}'{note_text} (Estimated delay: {delay} days)."
                            )
                            if delay > maximum_delay or primary_bottleneck_material is None:
                                maximum_delay = delay
                                primary_bottleneck_material = material["material_name"]
                                primary_supplier_name = po_sup

                    if po["status"] == "Rejected":
                        missing_materials_count += 1
                        delay = material_lead_time + 3
                        root_causes_list.append(
                            f"Supplier Rejection: Supplier '{po_sup}' rejected PO '{po['purchase_order_id']}' for material '{material['material_name']}' (Re-order delay: {delay} days)."
                        )
                        if delay > maximum_delay or primary_bottleneck_material is None:
                            maximum_delay = delay
                            primary_bottleneck_material = material["material_name"]
                            primary_supplier_name = po_sup

    if not root_causes_list:
        return {
            "root_cause": "Optimal Supply Chain Flow: All materials are in warehouse stock and production is on schedule.",
            "delay_days": 0,
            "has_bottleneck": False
        }

    combined_raw_causes = " | ".join(root_causes_list)
    sales_order_id = graph.get("sales_order_id", "Order")
    product_name = graph.get("product_name", "")
    customer_name = graph.get("customer_name", "Valued Customer")

    clean_root_cause_explanation = summarize_bottleneck_with_ai(
        sales_order_id=sales_order_id,
        raw_bottleneck=combined_raw_causes,
        delay_days=maximum_delay,
        product_name=product_name,
        primary_material=primary_bottleneck_material,
        customer_name=customer_name,
        supplier_name=primary_supplier_name,
        missing_count=missing_materials_count,
        unissued_po_count=unissued_po_count
    )

    return {
        "root_cause": clean_root_cause_explanation[:480],
        "raw_bottleneck": combined_raw_causes[:480],
        "delay_days": maximum_delay,
        "primary_bottleneck_material": primary_bottleneck_material,
        "primary_supplier_name": primary_supplier_name,
        "customer_name": customer_name,
        "missing_materials_count": missing_materials_count,
        "unissued_po_count": unissued_po_count,
        "has_bottleneck": True
    }
