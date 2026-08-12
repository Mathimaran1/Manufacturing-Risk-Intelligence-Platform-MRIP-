# ==============================================================================
# MRIP - Dynamic Test Interactive CLI (With Beginner-Friendly Code & KPIs)
# Purpose: Dynamic interactive CLI for testing all 8 steps of the MRIP platform:
#          1. Catalog & Order Placement
#          2. BOM & Warehouse Inventory Shortages
#          3. Supplier Selection & PO Issuance (With Split Allocation)
#          4. Supplier Counter Proposals
#          5. Admin Review & Approval
#          6. Multi-Model ML Risk Intelligence
#          7. Live AI Advisor Chatbot
#          8. Executive Manufacturing KPI Scorecard (Human Stories)
# ==============================================================================

import sys
import os
from datetime import date
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import engine, SessionLocal, Base
from app.models import (
    Product, Material, Inventory, Supplier, SupplierMaterial,
    BOM, SalesOrder, PurchaseOrder, PurchaseOrderItem, Notification
)


from app.services.business.business_process import (
    process_sales_order_logic,
    recommend_suppliers
)
from app.services.supplier.supplier_interaction import (
    supplier_accept_po,
    supplier_counter_proposal,
    supplier_reject_po,
    admin_accept_counter_proposal,
    admin_reject_counter_proposal
)
from app.services.risk.risk_engine import evaluate_order_risk
from app.services.risk.llm_assistant_engine import llm_answer_question
from app.services.analytics.kpi_analytics_engine import calculate_executive_kpis


def get_next_so_id(db: Session) -> str:
    """
    Queries DB for highest real customer Sales Order number and returns next sequential ID.
    Format: SO0201, SO0202 (matches CSV dataset SO0001..SO0200).
    Ignores test-suite temporary IDs (SO-1001+).
    """
    existing_ids = db.scalars(select(SalesOrder.sales_order_id)).all()
    max_num = 200  # Default base matching the 200 CSV orders

    for so_id in existing_ids:
        if not so_id:
            continue
        try:
            digits = "".join([c for c in so_id if c.isdigit()])
            if not digits:
                continue
            num = int(digits)

            # Ignore test suite temporary IDs (1001 to 1010)
            if 1001 <= num <= 1010:
                continue

            if num > max_num:
                max_num = num
        except ValueError:
            pass

    next_num = max_num + 1
    return f"SO{next_num:04d}"


def get_next_po_id(db: Session) -> str:
    """
    Queries DB for highest real Purchase Order number and returns next sequential ID.
    Format: PO0971, PO0972 (matches CSV dataset PO0001..PO0970).
    Ignores test-suite temporary IDs (PO-5001+).
    """
    existing_ids = db.scalars(select(PurchaseOrder.purchase_order_id)).all()
    max_num = 970  # Default base matching the 970 CSV purchase orders

    for po_id in existing_ids:
        if not po_id:
            continue
        try:
            digits = "".join([c for c in po_id if c.isdigit()])
            if not digits:
                continue
            num = int(digits)

            # Ignore test suite PO IDs (5000+)
            if num >= 5000:
                continue

            if num > max_num:
                max_num = num
        except ValueError:
            pass

    next_num = max_num + 1
    return f"PO{next_num:04d}"


def get_next_poi_id(db: Session) -> str:
    """
    Queries DB for highest PurchaseOrderItem ID and returns next sequential ID like POI0971.
    """
    existing_ids = db.scalars(select(PurchaseOrderItem.purchase_order_item_id)).all()
    max_num = 970
    for poi_id in existing_ids:
        if not poi_id:
            continue
        try:
            digits = "".join([c for c in poi_id if c.isdigit()])
            if not digits:
                continue
            num = int(digits)
            if num >= 5000:
                continue
            if num > max_num:
                max_num = num
        except ValueError:
            pass

    next_num = max_num + 1
    return f"POI{next_num:04d}"


def seed_demo_catalog(db: Session):
    """Ensures catalog products, BOMs, and suppliers exist in database."""
    Base.metadata.create_all(bind=engine)

    p1 = db.query(Product).filter_by(product_id="PROD-P200").first()
    if not p1:
        p1 = Product(product_id="PROD-P200", product_name="Smart Executive Desk", category="Furniture", unit_price=280.00)
        db.add(p1)

    m1 = db.query(Material).filter_by(material_id="MAT-1").first()
    if not m1:
        m1 = Material(material_id="MAT-1", material_name="Oak Wood", category="Raw Wood", unit="Plank", unit_cost=15.00, reorder_level=20, safety_stock=10)
        db.add(m1)

    m2 = db.query(Material).filter_by(material_id="MAT-M202").first()
    if not m2:
        m2 = Material(material_id="MAT-M202", material_name="Steel Leg Frames", category="Hardware", unit="Pair", unit_cost=25.00, reorder_level=10, safety_stock=5)
        db.add(m2)

    db.commit()

    b1 = db.query(BOM).filter_by(bom_id="BOM-200-1").first()
    if not b1:
        b1 = BOM(bom_id="BOM-200-1", product_id="PROD-P200", material_id="MAT-1", quantity_required=2, product_name="Smart Executive Desk", material_name="Oak Wood")
        db.add(b1)

    b2 = db.query(BOM).filter_by(bom_id="BOM-200-2").first()
    if not b2:
        b2 = BOM(bom_id="BOM-200-2", product_id="PROD-P200", material_id="MAT-M202", quantity_required=1, product_name="Smart Executive Desk", material_name="Steel Leg Frames")
        db.add(b2)

    # Ensure any extra products missing BOM entries get a default BOM assigned to MAT-1 (Oak Wood)
    no_bom_prods = db.query(Product).all()
    for idx, p in enumerate(no_bom_prods, 1):
        has_bom = db.query(BOM).filter_by(product_id=p.product_id).first()
        if not has_bom:
            db.add(BOM(
                bom_id=f"BOM-G{idx:03d}",
                product_id=p.product_id,
                material_id="MAT-1",
                quantity_required=1.0,
                product_name=p.product_name,
                material_name="Oak Wood"
            ))

    inv1 = db.query(Inventory).filter_by(material_id="MAT-1").first()
    if not inv1:
        inv1 = Inventory(inventory_id="INV-I201", material_id="MAT-1", material_name="Oak Wood", current_stock=100, reserved_stock=0, available_stock=100, inventory_status="Normal")
        db.add(inv1)

    inv2 = db.query(Inventory).filter_by(inventory_id="INV-I202").first()
    if not inv2:
        inv2 = Inventory(inventory_id="INV-I202", material_id="MAT-M202", material_name="Steel Leg Frames", current_stock=100, reserved_stock=0, available_stock=100, inventory_status="Normal")
        db.add(inv2)

    sup = db.query(Supplier).filter_by(supplier_id="SUP-S201").first()
    if not sup:
        sup = Supplier(supplier_id="SUP-S201", supplier_name="TimberCraft Co", status="Active", trust_score=95.0, city="Portland", country="USA")
        db.add(sup)
        db.flush()
        sm = SupplierMaterial(supplier_material_id="SM-S201-1", supplier_id="SUP-S201", material_id="MAT-1", supplier_name="TimberCraft Co", material_name="Oak Wood", unit_price=18.00, lead_time=4, maximum_capacity=1000)
        db.add(sm)

    db.commit()


def print_banner():
    print("\n" + "=" * 75)
    print("      MRIP MANUFACTURING PLATFORM - DYNAMIC TEST CLI")
    print("=" * 75)


def print_menu(active_so_id=None, active_po_id=None):
    so_str = f" [{active_so_id}]" if active_so_id else ""
    po_str = f" [{active_po_id}]" if active_po_id else ""

    print("\nSELECT AN ACTION TO TEST:")
    print(f"  [1] View Product Catalog & Place New Sales Order{so_str}")
    print(f"  [2] Check BOM & Warehouse Inventory Shortages")
    print(f"  [3] Pick Supplier & Issue Purchase Orders (Capacity Checked){po_str}")
    print(f"  [4] Simulate Supplier Counter Proposal (Interactive)")
    print(f"  [5] Admin Review Counter Proposal (View Notes & Approve/Reject)")
    print(f"  [6] Calculate Multi-Model ML Risk")
    print(f"  [7] Chat Live with AI Advisor")
    print(f"  [8] View Executive Manufacturing KPI Scorecard (Human Stories)")
    print(f"  [9] Reset Database Seed Data")
    print(f"  [10] Check Warehouse Inventory Stock (Materials & Products)")
    print(f"  [11] View Admin System Notifications & Risk Alerts")
    print(f"  [12] Exit CLI")


def prompt_for_so_id(active_so_id: str, db: Session) -> str:
    default_prompt = f" [{active_so_id}]" if active_so_id else ""
    user_input = input(f"\nEnter Sales Order ID{default_prompt} (Press Enter to use default): ").strip()
    target_id = user_input if user_input else active_so_id

    if not target_id:
        print("  Creating a new Sales Order automatically...")
        target_id = get_next_so_id(db)
        so = SalesOrder(sales_order_id=target_id, customer_name="Enterprise Corp", customer_email="procurement@enterprise.com", product_id="PROD-P200", product_name="Smart Executive Desk", order_quantity=10, order_date=date.today(), required_delivery_date=date.today(), status="Pending")
        db.add(so)
        db.commit()

    return target_id


def handle_capacity_deficit_interactive(mat_id: str, mat_name: str, unallocated_qty: int, so_id: str, product_id: str, product_name: str, db: Session):
    """
    Presents an interactive menu when all supplier capacities are exhausted,
    allowing the user to negotiate Emergency Overtime Rush or Onboard a New Supplier.
    """
    print("\n  " + "=" * 80)
    print(f"  🚨 CAPACITY DEFICIT ALERT: ALL PRE-QUALIFIED SUPPLIERS AT 100% CAPACITY LIMIT!")
    print(f"  Unallocated shortage remaining: {unallocated_qty:,} units of '{mat_name}'")
    print("  " + "=" * 80)
    print("  Select Resolution Action:")
    print("    [1] Negotiate Emergency Overtime Rush (Issue Overtime PO with +15% Rate & Extra Days)")
    print("    [2] Onboard & Register a New Supplier (Add New Supplier to Database & Issue PO)")
    print("    [3] Log Capacity Deficit Alert to Admin System Notifications (Exit Step 3)")
    
    choice = input("  Choose Action (1/2/3) [Default: 1]: ").strip() or "1"

    if choice == "1":
        top_sup = db.scalar(select(Supplier).where(Supplier.status == "Active"))
        sup_id = top_sup.supplier_id if top_sup else "SUP-S201"
        sup_name = top_sup.supplier_name if top_sup else "TimberCraft Co"

        ot_qty_input = input(f"  Enter Overtime Quantity [Default: {unallocated_qty}]: ").strip() or str(unallocated_qty)
        ot_qty = int(ot_qty_input) if ot_qty_input.isdigit() else unallocated_qty

        ot_delay_input = input("  Enter Overtime Extra Delivery Days [Default: 5]: ").strip() or "5"
        ot_delay = int(ot_delay_input) if ot_delay_input.isdigit() else 5

        ot_price_input = input("  Enter Overtime Unit Price Rate [Default: $20.70]: ").strip() or "20.70"
        ot_price = float(ot_price_input) if ot_price_input.replace('.', '', 1).isdigit() else 20.70

        po_id = get_next_po_id(db)
        poi_id = get_next_poi_id(db)
        ot_note = f"Emergency Overtime Shift (+{ot_delay} days delay, ${ot_price:.2f}/unit overtime rate)"

        po = PurchaseOrder(
            purchase_order_id=po_id,
            sales_order_id=so_id,
            supplier_id=sup_id,
            supplier_name=sup_name,
            order_date=date.today(),
            expected_delivery_date=date.today(),
            status="Counter Proposed",
            counter_proposal_notes=ot_note,
            proposed_quantity=ot_qty,
            proposed_unit_price=ot_price
        )
        db.add(po)
        db.flush()

        poi = PurchaseOrderItem(
            purchase_order_item_id=poi_id,
            purchase_order_id=po_id,
            material_id=mat_id,
            material_name=mat_name,
            product_id=product_id,
            product_name=product_name,
            quantity=ot_qty,
            unit_price=ot_price,
            total_price=round(ot_qty * ot_price, 2)
        )
        db.add(poi)
        db.commit()

        print(f"\n  [EMERGENCY OVERTIME PO ISSUED SUCCESSFUL]")
        print(f"  • PO ID               : '{po_id}' (Status: COUNTER PROPOSED)")
        print(f"  • Supplier            : {sup_name}")
        print(f"  • Overtime Quantity   : {ot_qty:,} units")
        print(f"  • Overtime Price Rate : ${ot_price:,.2f} / unit")
        print(f"  • Extra Lead Time     : +{ot_delay} days")
        print(f"  👉 Recommended Next Step: Select Option [5] for Admin Review to approve this overtime PO!")
        return po_id

    elif choice == "2":
        print("\n--- ONBOARD NEW SUPPLIER ---")
        new_sup_name = input("  Enter New Supplier Name [Default: Apex Wood Materials]: ").strip() or "Apex Wood Materials"
        new_price_input = input("  Enter Offered Unit Price ($) [Default: 3.10]: ").strip() or "3.10"
        new_price = float(new_price_input) if new_price_input.replace('.', '', 1).isdigit() else 3.10

        new_lead_input = input("  Enter Offered Delivery Lead Time (Days) [Default: 4]: ").strip() or "4"
        new_lead = int(new_lead_input) if new_lead_input.isdigit() else 4

        new_cap_input = input(f"  Enter Maximum Supply Capacity (Units) [Default: {max(5000, unallocated_qty)}]: ").strip() or str(max(5000, unallocated_qty))
        new_cap = int(new_cap_input) if new_cap_input.isdigit() else max(5000, unallocated_qty)

        new_sup_id = f"SUP-NEW{db.query(Supplier).count() + 1:03d}"
        new_sm_id = f"SM-NEW{db.query(SupplierMaterial).count() + 1:03d}"

        new_sup = Supplier(
            supplier_id=new_sup_id,
            supplier_name=new_sup_name,
            status="Active",
            trust_score=92.0,
            city="Seattle",
            country="USA"
        )
        db.add(new_sup)
        db.flush()

        new_sm = SupplierMaterial(
            supplier_material_id=new_sm_id,
            supplier_id=new_sup_id,
            supplier_name=new_sup_name,
            material_id=mat_id,
            material_name=mat_name,
            unit_price=new_price,
            lead_time=new_lead,
            maximum_capacity=new_cap
        )
        db.add(new_sm)
        db.commit()

        print(f"\n  [NEW SUPPLIER ONBOARDED SUCCESSFUL]")
        print(f"  • Supplier ID   : {new_sup_id}")
        print(f"  • Supplier Name : {new_sup_name}")
        print(f"  • Capacity      : {new_cap:,} units @ ${new_price:.2f}/unit (Lead Time: {new_lead} days)")

        po_id = get_next_po_id(db)
        poi_id = get_next_poi_id(db)
        po = PurchaseOrder(
            purchase_order_id=po_id,
            sales_order_id=so_id,
            supplier_id=new_sup_id,
            supplier_name=new_sup_name,
            order_date=date.today(),
            expected_delivery_date=date.today(),
            status="Pending"
        )
        db.add(po)
        db.flush()

        poi = PurchaseOrderItem(
            purchase_order_item_id=poi_id,
            purchase_order_id=po_id,
            material_id=mat_id,
            material_name=mat_name,
            product_id=product_id,
            product_name=product_name,
            quantity=unallocated_qty,
            unit_price=new_price,
            total_price=round(unallocated_qty * new_price, 2)
        )
        db.add(poi)
        db.commit()

        print(f"\n  [PO ISSUED TO NEW SUPPLIER]")
        print(f"  • Issued PO '{po_id}' to '{new_sup_name}' for {unallocated_qty:,} units!")
        print(f"  👉 Recommended Next Step: Select Option [4] to simulate supplier acceptance!")
        return po_id

    else:
        notif = Notification(
            notification_id=f"NOTIF-{db.query(Notification).count() + 1:04d}",
            purchase_order_id=so_id,
            sales_order_id=so_id,
            supplier_id="ALL",
            message=f"CAPACITY DEFICIT EXHAUSTION: 100% of pre-qualified supplier capacity exhausted for {mat_name} ({unallocated_qty:,} units missing).",
            status="Warning",
            created_at=datetime.utcnow()
        )
        db.add(notif)
        db.commit()
        print(f"\n  [ALERT LOGGED] Capacity Deficit Alert logged to Admin System Notifications (#11).")
        return None


def main():
    db_init: Session = SessionLocal()
    try:
        seed_demo_catalog(db_init)
    finally:
        db_init.close()

    print_banner()

    session_id = "user_manual_cli_session"
    active_so_id = None
    active_po_id = None

    while True:
        print_menu(active_so_id, active_po_id)
        choice = input("\nEnter choice (1-12): ").strip()

        db: Session = SessionLocal()
        try:
            if choice == "1":
                print("\n--- [STEP 1] PRODUCT CATALOG & NEW SALES ORDER ---")
                products = db.query(Product).all()
                print("\nAvailable Finished Products in Catalog:")
                for idx, p in enumerate(products, 1):
                    print(f"  [{idx}] {p.product_name} (ID: {p.product_id}) - ${float(p.unit_price):,.2f} [{p.category}]")

                prod_choice = input(f"\nSelect Product (1-{len(products)}) [Default: 1]: ").strip() or "1"
                try:
                    selected_prod = products[int(prod_choice) - 1]
                except Exception:
                    selected_prod = products[0]

                cust_name = input("Enter Customer Name [Default: Enterprise Corp]: ").strip() or "Enterprise Corp"
                
                while True:
                    qty_input = input("Enter Quantity [Default: 10]: ").strip() or "10"
                    try:
                        qty = int(qty_input)
                        if qty <= 0:
                            print("  [ERROR] Quantity must be greater than 0! Please try again.")
                            continue
                        break
                    except ValueError:
                        print("  [ERROR] Invalid number! Please enter a valid positive integer.")

                so_id = get_next_so_id(db)

                so = SalesOrder(
                    sales_order_id=so_id,
                    customer_name=cust_name,
                    customer_email="procurement@enterprise.com",
                    product_id=selected_prod.product_id,
                    product_name=selected_prod.product_name,
                    order_quantity=qty,
                    order_date=date.today(),
                    required_delivery_date=date.today(),
                    status="Pending"
                )
                db.add(so)
                db.commit()

                # Immediately execute business process logic to reserve warehouse inventory stock
                process_sales_order_logic(so_id, db)

                active_so_id = so_id
                print(f"\n  [SUCCESS] Placed Sales Order '{so_id}' for {qty} units of '{selected_prod.product_name}'!")
                print(f"  Sales Order '{so_id}' set as active context. Inventory stock reserved.")
                print(f"  👉 Recommended Next Step: Select Option [2] to inspect Bill of Materials (BOM) & check warehouse stock shortages!")

            elif choice == "2":
                print("\n--- [STEP 2] BOM & WAREHOUSE INVENTORY SHORTAGE CHECK ---")
                print("  • Purpose: Breaks down the finished product into raw materials, checks warehouse stock, and calculates net shortages.")
                so_id = prompt_for_so_id(active_so_id, db)
                active_so_id = so_id

                # Run business logic to ensure stock reservations and shortage calculations are current
                res = process_sales_order_logic(so_id, db)

                so_rec = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == so_id))
                if so_rec:
                    bom_items = db.scalars(select(BOM).where(BOM.product_id == so_rec.product_id)).all()
                    print(f"\n  ========================================================================")
                    print(f"  BILL OF MATERIALS (BOM) BREAKDOWN FOR '{so_rec.product_name}' ({so_rec.order_quantity:,} units ordered)")
                    print(f"  ========================================================================")
                    print(f"  {'Material Name':<28} | {'Qty/Unit':<8} | {'Total Needed':<12} | {'Current Stock':<14} | {'BOM Status':<15}")
                    print(f"  " + "-" * 82)
                    for b in bom_items:
                        tot_req = int(b.quantity_required * so_rec.order_quantity)
                        inv_rec = db.scalar(select(Inventory).where(Inventory.material_id == b.material_id))
                        curr_stk = inv_rec.current_stock if inv_rec else 0
                        res_stk = inv_rec.reserved_stock if inv_rec else 0
                        avail_stk = inv_rec.available_stock if inv_rec else 0

                        if (res_stk >= tot_req) or ((avail_stk + res_stk) >= tot_req):
                            bom_status = "🟢 FULLY COVERED"
                        else:
                            bom_status = "⚠️ SHORTAGE"

                        tot_str = f"{tot_req:,}"
                        curr_str = f"{curr_stk:,}"
                        print(f"  {b.material_name:<28} | {b.quantity_required:<8.1f} | {tot_str:<12} | {curr_str:<14} | {bom_status:<15}")
                    print(f"  ========================================================================\n")

                print(f"  Sales Order Status: {res.get('status')}")

                if res.get("status") == "error":
                    print(f"  [ERROR] {res.get('message')}")
                else:
                    print(f"  Shortage Summary: {res.get('message')}")
                    shortages = res.get("shortages", [])
                    if shortages:
                        print("\n  Material Shortages Breakdown:")
                        total_est_po_cost = 0.0
                        for s in shortages:
                            needed_str = f"{s.get('total_quantity_needed', s['shortage']):,} units"
                            reserved_str = f"{s.get('reserved_stock', 0):,} units"
                            shortage_str = f"{s['shortage']:,} units"
                            price_str = f"${s.get('est_unit_price', 0.0):,.2f}"
                            total_cost = s.get('est_total_price', 0.0)
                            total_est_po_cost += total_cost
                            
                            print(f"    -> Material: '{s['material_name']}' (ID: {s['material_id']})")
                            print(f"       • Total Needed: {needed_str} | Warehouse Stock Reserved: {reserved_str}")
                            print(f"       • Net Shortage: {shortage_str}")
                            print(f"       • Est. Unit Price: {price_str} / unit | Est. Total Purchase Cost: ${total_cost:,.2f}")
                        print(f"\n  [ESTIMATED TOTAL PROCUREMENT COST]: ${total_est_po_cost:,.2f}")
                        print(f"  👉 Recommended Next Step: Select Option [3] to run multi-criteria supplier allocation & issue Purchase Orders!")
                    else:
                        print("\n  [SUCCESS] All BOM materials reserved from warehouse stock! Production ready.")
                        print(f"  👉 Recommended Next Step: Select Option [6] to run ML Risk Prediction or Option [8] for KPI Scorecards!")

            elif choice == "3":
                print("\n--- [STEP 3] SUPPLIER SELECTION & PURCHASE ORDER ALLOCATION ---")
                so_id = prompt_for_so_id(active_so_id, db)
                active_so_id = so_id

                so_record = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == so_id))
                product_id = so_record.product_id if so_record else "PRD0001"
                product_name = so_record.product_name if so_record else "Product"
                ord_qty = so_record.order_quantity if so_record else 1

                res = process_sales_order_logic(so_id, db)
                shortages = res.get("shortages", [])

                # Always display BOM Breakdown Table in Option 3
                boms = db.scalars(select(BOM).where(BOM.product_id == product_id)).all()
                if boms:
                    print(f"\n  BILL OF MATERIALS (BOM) BREAKDOWN FOR SALES ORDER '{so_id}':")
                    print(f"  • Product: '{product_name}' (ID: {product_id}) | Order Quantity: {ord_qty:,} units")
                    print(f"  " + "=" * 80)
                    print(f"  {'Material Name':<26} | {'Req/Unit':<8} | {'Total Req':<10} | {'Stock Res.':<10} | {'PO Active':<10} | {'Status':<14}")
                    print(f"  " + "-" * 80)
                    for b in boms:
                        qty_req = getattr(b, 'quantity_required', getattr(b, 'quantity', 1))
                        tot_req = int(qty_req * ord_qty)
                        inv_rec = db.scalar(select(Inventory).where(Inventory.material_id == b.material_id))
                        res_stk = inv_rec.reserved_stock if inv_rec else 0
                        
                        active_poi = db.scalars(
                            select(PurchaseOrderItem)
                            .join(PurchaseOrder, PurchaseOrderItem.purchase_order_id == PurchaseOrder.purchase_order_id)
                            .where(PurchaseOrder.sales_order_id == so_id, PurchaseOrderItem.material_id == b.material_id, PurchaseOrder.status != "Rejected")
                        ).all()
                        active_po_qty = sum(p.quantity for p in active_poi)

                        if (res_stk + active_po_qty) >= tot_req:
                            bom_status = "🟢 FULLY COVERED"
                        elif active_po_qty > 0:
                            bom_status = "🟡 PARTIAL PO"
                        else:
                            bom_status = "⚠️ SHORTAGE"

                        print(f"  {b.material_name:<26} | {qty_req:<8.1f} | {tot_req:<10,} | {res_stk:<10,} | {active_po_qty:<10,} | {bom_status:<14}")
                    print(f"  " + "=" * 80)

                existing_pos = db.scalars(select(PurchaseOrder).where(PurchaseOrder.sales_order_id == so_id, PurchaseOrder.status != "Rejected")).all()
                if existing_pos:
                    print(f"\n  ACTIVE PURCHASE ORDERS ISSUED FOR '{so_id}':")
                    for p in existing_pos:
                        print(f"    • PO ID: '{p.purchase_order_id}' | Supplier: '{p.supplier_name}' | Status: {p.status}")

                if not shortages:
                    print(f"\n  ==========================================================================")
                    print(f"  [FULFILLMENT STATUS SUMMARY FOR SALES ORDER '{so_id}']")
                    print(f"  ==========================================================================")
                    print(f"  • Material Requirements Status  : 100% COVERED by Warehouse Stock & Active POs!")
                    print(f"  • Outstanding Net Shortage     : 0 units (Ready for Manufacturing Assembly!)")
                    print(f"  ==========================================================================")
                    print(f"  👉 Recommended Next Step: Select Option [4] to simulate supplier acceptance, Option [6] for ML Risk calculation, or Option [8] for KPI Scorecards!")
                else:
                    print(f"\n  Sales Order '{so_id}' has {len(shortages)} Material Shortage(s) to Fulfill:")
                    for idx_s, item_s in enumerate(shortages, 1):
                        tot_cost = item_s.get('est_total_price', 0.0)
                        print(f"    [{idx_s}] Material: '{item_s['material_name']}' (ID: {item_s['material_id']}) | Shortage: {item_s['shortage']:,} units | Est. Total Cost: ${tot_cost:,.2f}")

                    issued_pos = []
                    total_materials_count = len(shortages)
                    for item_idx, s in enumerate(shortages, 1):
                        mat_id = s["material_id"]
                        mat_name = s["material_name"]
                        needed_qty = s["shortage"]

                        print("\n" + "=" * 75)
                        print(f"  [PROCESSING MATERIAL {item_idx} OF {total_materials_count}]: '{mat_name}' ({needed_qty} units short)")
                        print("=" * 75)

                        suppliers = recommend_suppliers(mat_id, needed_qty, db)
                        if not suppliers:
                            print(f"  [WARNING] No pre-qualified suppliers found for Material ID '{mat_id}'.")
                            continue

                        print("\n  Pre-Qualified Suppliers Available:")
                        available_suppliers = []
                        for idx, sup in enumerate(suppliers, 1):
                            rem_cap = sup.get('maximum_capacity', 0)
                            tot_cap = sup.get('total_capacity', rem_cap)
                            used_cap = sup.get('used_capacity', 0)
                            
                            if rem_cap > 0:
                                available_suppliers.append(sup)
                                cap_info = f"Available Capacity: {rem_cap:,} / {tot_cap:,} units"
                            else:
                                cap_info = f"Capacity: EXHAUSTED ({used_cap:,} / {tot_cap:,} units allocated)"

                            print(f"     [{idx}] {sup['supplier_name']} (ID: {sup['supplier_id']}) -> Price: ${sup['unit_price']}/unit | Delivery: {sup['lead_time']} Days | {cap_info}")

                        if not available_suppliers:
                            def_po_id = handle_capacity_deficit_interactive(mat_id, mat_name, needed_qty, so_id, product_id, product_name, db)
                            if def_po_id:
                                active_po_id = def_po_id
                            continue

                        alloc_mode = input("\n  Allocation Mode:\n    [A] Automatic Single-Supplier Issue\n    [M] Manual Split Allocation Across Multiple Suppliers\n  Choose Option (A/M) [Default: A]: ").strip().upper() or "A"

                        if alloc_mode == "M":
                            unallocated = needed_qty
                            while unallocated > 0:
                                print(f"\n  [UNALLOCATED SHORTAGE REMAINING: {unallocated:,} units]")
                                s_choice = input(f"  Select Supplier (1-{len(suppliers)}): ").strip()
                                try:
                                    selected_sup = suppliers[int(s_choice) - 1]
                                except Exception:
                                    selected_sup = suppliers[0]

                                max_cap = selected_sup.get("maximum_capacity", unallocated) or unallocated
                                std_price = selected_sup['unit_price']
                                std_lead = selected_sup['lead_time']

                                if unallocated > max_cap and max_cap > 0:
                                    print(f"\n  " + "-" * 65)
                                    print(f"  [DUAL-TRANCHE ALLOCATION OPTION FOR '{selected_sup['supplier_name']}']")
                                    print(f"   Standard Available Capacity: {max_cap:,} units (Price: ${std_price}/unit | Lead Time: {std_lead} Days)")
                                    print(f"   Total Shortage Remaining   : {unallocated:,} units")
                                    print(f"  " + "-" * 65)
                                    print("  Allocation Strategy:")
                                    print(f"    [1] Standard Capacity Only (Issue PO for {max_cap:,} units @ ${std_price}, ON TIME!)")
                                    print(f"    [2] Dual-Tranche Order (PO #1: {max_cap:,} units On-Time + PO #2: Emergency Overtime Rush Tranche)")
                                    strat_choice = input("  Select Strategy (1/2) [Default: 1]: ").strip() or "1"

                                    if strat_choice == "2":
                                        ot_qty_input = input(f"  Enter Emergency Overtime Quantity [Default: {min(unallocated - max_cap, 5000)}]: ").strip() or str(min(unallocated - max_cap, 5000))
                                        try:
                                            ot_qty = int(ot_qty_input)
                                        except ValueError:
                                            ot_qty = min(unallocated - max_cap, 5000)

                                        ot_delay_input = input("  Enter Overtime Extra Lead Time Days [Default: 5]: ").strip() or "5"
                                        try:
                                            ot_delay = int(ot_delay_input)
                                        except ValueError:
                                            ot_delay = 5

                                        default_ot_price = round(std_price * 1.15, 2)
                                        ot_price_input = input(f"  Enter Overtime Premium Unit Price [Default: ${default_ot_price}]: ").strip() or str(default_ot_price)
                                        try:
                                            ot_price = float(ot_price_input)
                                        except ValueError:
                                            ot_price = default_ot_price

                                        # --- OVERTIME PREMIUM COST CALCULATOR DISPLAY CARD ---
                                        std_cost = round(ot_qty * std_price, 2)
                                        ot_cost = round(ot_qty * ot_price, 2)
                                        diff_cost = round(ot_cost - std_cost, 2)
                                        pct_diff = round(((ot_price - std_price) / std_price) * 100, 1) if std_price > 0 else 0.0

                                        print(f"\n  " + "=" * 65)
                                        print(f"  [OVERTIME PREMIUM COST CALCULATOR]")
                                        print(f"  • Standard Cost           : ${std_cost:,.2f} ({ot_qty:,} units @ ${std_price:.2f}/unit)")
                                        print(f"  • Overtime Expedited Cost : ${ot_cost:,.2f} ({ot_qty:,} units @ ${ot_price:.2f}/unit, +{pct_diff:.1f}%)")
                                        print(f"  • Extra Premium Fee Paid  : +${diff_cost:,.2f}")
                                        print(f"  " + "=" * 65)

                                        # --- TRANCHE 1: Standard On-Time PO ---
                                        po1_id = get_next_po_id(db)
                                        poi1_id = get_next_poi_id(db)
                                        po1 = PurchaseOrder(purchase_order_id=po1_id, sales_order_id=so_id, supplier_id=selected_sup['supplier_id'], supplier_name=selected_sup['supplier_name'], order_date=date.today(), expected_delivery_date=date.today(), status="Accepted")
                                        db.add(po1)
                                        db.flush()
                                        poi1 = PurchaseOrderItem(purchase_order_item_id=poi1_id, purchase_order_id=po1_id, material_id=mat_id, material_name=mat_name, product_id=product_id, product_name=product_name, quantity=max_cap, unit_price=std_price, total_price=round(max_cap * std_price, 2))
                                        db.add(poi1)

                                        # --- TRANCHE 2: Emergency Overtime Delayed PO ---
                                        po2_id = get_next_po_id(db)
                                        poi2_id = get_next_poi_id(db)
                                        ot_note = f"Emergency Overtime Tranche (+{ot_delay} days delay, ${ot_price:.2f}/unit overtime rate)"
                                        po2 = PurchaseOrder(purchase_order_id=po2_id, sales_order_id=so_id, supplier_id=selected_sup['supplier_id'], supplier_name=selected_sup['supplier_name'], order_date=date.today(), expected_delivery_date=date.today(), status="Counter Proposed", counter_proposal_notes=ot_note, proposed_quantity=ot_qty, proposed_unit_price=ot_price)
                                        db.add(po2)
                                        db.flush()
                                        poi2 = PurchaseOrderItem(purchase_order_item_id=poi2_id, purchase_order_id=po2_id, material_id=mat_id, material_name=mat_name, product_id=product_id, product_name=product_name, quantity=ot_qty, unit_price=ot_price, total_price=round(ot_qty * ot_price, 2))
                                        db.add(poi2)
                                        db.commit()

                                        issued_pos.extend([po1_id, po2_id])
                                        active_po_id = po2_id
                                        allocated_total = max_cap + ot_qty
                                        unallocated -= allocated_total
                                        total_lead2 = std_lead + ot_delay
                                        tot_cost2 = round(ot_qty * ot_price, 2)
                                        print(f"\n  ========================================================================")
                                        print(f"  [DUAL-TRANCHE SUCCESSFUL OVERTIME SPLIT - 2 POs ISSUED]")
                                        print(f"  ========================================================================")
                                        print(f"  • PO #1 (Standard Capacity Tranche):")
                                        print(f"    - PO ID               : '{po1_id}' (Status: ACCEPTED - Ready for Production)")
                                        print(f"    - Quantity            : {max_cap:,} units (100% of standard max capacity)")
                                        print(f"    - Unit Price          : ${std_price:,.2f} / unit (Standard Rate)")
                                        print(f"    - Delivery Arrival    : On-time in {std_lead} business days")
                                        print(f"    - Total PO #1 Cost    : ${round(max_cap * std_price, 2):,.2f}")
                                        print(f"\n  • PO #2 (Emergency Overtime Counter Proposal Tranche):")
                                        print(f"    - PO ID               : '{po2_id}' (Status: COUNTER PROPOSED - Awaiting Admin Review)")
                                        print(f"    - Overtime Quantity   : {ot_qty:,} units")
                                        print(f"    - Overtime Unit Price : ${ot_price:,.2f} / unit (+{pct_diff:.1f}% overtime premium)")
                                        print(f"    - Total Delivery Time : {total_lead2} business days ({std_lead} std + {ot_delay} overtime extra days)")
                                        print(f"    - Total PO #2 Cost    : ${tot_cost2:,.2f} (Includes +${diff_cost:,.2f} overtime premium fee)")
                                        print(f"  ========================================================================")
                                        print(f"  👉 Recommended Next Step: Select Option [5] for Admin Review to inspect & approve PO #2 ('{po2_id}')!")
                                        continue

                                default_alloc = min(unallocated, max_cap)
                                qty_to_alloc_input = input(f"  Enter quantity to allocate to '{selected_sup['supplier_name']}' [Default: {default_alloc}]: ").strip() or str(default_alloc)
                                
                                try:
                                    qty_to_alloc = int(qty_to_alloc_input)
                                except ValueError:
                                    qty_to_alloc = default_alloc

                                if qty_to_alloc > max_cap and max_cap > 0:
                                    print(f"  [NOTICE] Entered quantity ({qty_to_alloc}) exceeds available capacity ({max_cap}). Capping allocation at {max_cap} units.")
                                    qty_to_alloc = max_cap

                                po_id = get_next_po_id(db)
                                poi_id = get_next_poi_id(db)
                                new_po = PurchaseOrder(purchase_order_id=po_id, sales_order_id=so_id, supplier_id=selected_sup['supplier_id'], supplier_name=selected_sup['supplier_name'], order_date=date.today(), expected_delivery_date=date.today(), status="Pending")
                                db.add(new_po)
                                db.flush()

                                poi = PurchaseOrderItem(purchase_order_item_id=poi_id, purchase_order_id=po_id, material_id=mat_id, material_name=mat_name, product_id=product_id, product_name=product_name, quantity=qty_to_alloc, unit_price=selected_sup['unit_price'], total_price=round(qty_to_alloc * selected_sup['unit_price'], 2))
                                db.add(poi)
                                db.commit()

                                issued_pos.append(po_id)
                                active_po_id = po_id
                                unallocated -= qty_to_alloc
                                print(f"     -> Issued PO '{po_id}' (Item: {poi_id}) to {selected_sup['supplier_name']} for {qty_to_alloc:,} units!")

                            print(f"\n  [SUCCESS] All {needed_qty:,} units allocated across {len(issued_pos)} Purchase Orders!")

                        else:
                            # Automatic Multi-Supplier Waterfall Allocation
                            print("\n  " + "-" * 75)
                            print("  [AUTOMATIC PO ALLOCATION & WATERFALL CAPACITY ENGINE]")
                            print("  • Supplier Ranking Formula : 40% Price Score + 30% Lead Time Score + 30% Trust Score")
                            print("  • Single Supplier Handling : If Shortage <= Capacity -> Issues 1 PO for 100% quantity.")
                            print("  • Waterfall Capacity Split: If Shortage > Capacity -> Issues PO #1 up to max capacity,")
                            print("                               spills over to PO #2, PO #3... across all pre-qualified suppliers!")
                            print("  • Multi-Supplier Deficit   : If ALL suppliers combined cannot handle the shortage, MRIP allocates max")
                            print("                               capacity, flags a 'Capacity Deficit Alert', and logs an Admin Notification!")
                            print("  • Multi-Material Bundling  : Updates cumulative capacity across materials in real time.")
                            print("  " + "-" * 75)

                            unallocated = needed_qty
                            auto_issued_count = 0
                            alloc_details = []

                            for sup in suppliers:
                                if unallocated <= 0:
                                    break

                                # Filter out any supplier whose Purchase Order was previously REJECTED for this Sales Order & material
                                rej_po = db.scalar(
                                    select(PurchaseOrder)
                                    .join(PurchaseOrderItem, PurchaseOrder.purchase_order_id == PurchaseOrderItem.purchase_order_id)
                                    .where(
                                        PurchaseOrder.sales_order_id == so_id,
                                        PurchaseOrder.supplier_id == sup['supplier_id'],
                                        PurchaseOrderItem.material_id == mat_id,
                                        PurchaseOrder.status == "Rejected"
                                    )
                                )
                                if rej_po:
                                    print(f"     -> ❌ [SKIP REJECTED SUPPLIER] Skipping '{sup['supplier_name']}' (Previous PO '{rej_po.purchase_order_id}' was REJECTED).")
                                    continue
                                
                                max_cap = sup.get("maximum_capacity", 0)
                                if max_cap is None or max_cap <= 0:
                                    continue

                                qty_to_alloc = min(unallocated, max_cap)
                                po_id = get_next_po_id(db)
                                poi_id = get_next_poi_id(db)

                                new_po = PurchaseOrder(
                                    purchase_order_id=po_id,
                                    sales_order_id=so_id,
                                    supplier_id=sup['supplier_id'],
                                    supplier_name=sup['supplier_name'],
                                    order_date=date.today(),
                                    expected_delivery_date=date.today(),
                                    status="Pending"
                                )
                                db.add(new_po)
                                db.flush()

                                poi = PurchaseOrderItem(
                                    purchase_order_item_id=poi_id,
                                    purchase_order_id=po_id,
                                    material_id=mat_id,
                                    material_name=mat_name,
                                    product_id=product_id,
                                    product_name=product_name,
                                    quantity=qty_to_alloc,
                                    unit_price=sup['unit_price'],
                                    total_price=round(qty_to_alloc * sup['unit_price'], 2)
                                )
                                db.add(poi)
                                db.commit()

                                issued_pos.append(po_id)
                                active_po_id = po_id
                                auto_issued_count += 1
                                unallocated -= qty_to_alloc
                                alloc_details.append(f"PO '{po_id}' ({sup['supplier_name']}: {qty_to_alloc:,} units)")
                                print(f"     -> [AUTO ALLOCATED] Issued PO '{po_id}' to '{sup['supplier_name']}' for {qty_to_alloc:,} units (Price: ${sup['unit_price']}/unit)")

                            if unallocated == 0:
                                if auto_issued_count == 1:
                                    print(f"\n  [SUCCESS - SCENARIO 1: SINGLE SUPPLIER FULFILLMENT]")
                                    print(f"  100% of {needed_qty:,} units fulfilled by top-ranked supplier in a single PO ('{issued_pos[-1]}').")
                                else:
                                    print(f"\n  [SUCCESS - SCENARIO 2: MULTI-SUPPLIER WATERFALL SPLIT]")
                                    print(f"  Required shortage ({needed_qty:,} units) exceeded single supplier capacity!")
                                    print(f"  MRIP automatically split allocation across {auto_issued_count} POs: {', '.join(alloc_details)}.")
                            else:
                                def_po_id = handle_capacity_deficit_interactive(mat_id, mat_name, unallocated, so_id, product_id, product_name, db)
                                if def_po_id:
                                    active_po_id = def_po_id
                                    issued_pos.append(def_po_id)
                            print(f"\n  👉 Recommended Next Step: Select Option [4] to simulate supplier acceptance or counter proposals!")

            elif choice == "4":
                print("\n--- [STEP 4] SIMULATING SUPPLIER COUNTER PROPOSAL ---")
                po_prompt = f" [{active_po_id}]" if active_po_id else ""
                po_id_input = input(f"Enter Purchase Order ID (or Sales Order ID){po_prompt} (Press Enter to use default): ").strip()
                po_id = po_id_input if po_id_input else active_po_id

                if not po_id:
                    print("  [ERROR] No active PO found. Please run Option [3] to issue a PO first.")
                    continue

                po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == po_id))
                if not po:
                    # Smart resolution: Check if the user entered a Sales Order ID (e.g. SO0204)
                    linked_pos = db.scalars(select(PurchaseOrder).where(PurchaseOrder.sales_order_id == po_id)).all()
                    if linked_pos:
                        print(f"\n  [SMART LOOKUP] '{po_id}' is a Sales Order with {len(linked_pos)} Purchase Order(s):")
                        for idx_p, p in enumerate(linked_pos, 1):
                            print(f"     [{idx_p}] PO ID: {p.purchase_order_id} | Supplier: {p.supplier_name} | Status: {p.status}")
                        p_choice = input(f"  Select Purchase Order (1-{len(linked_pos)}) [Default: 1]: ").strip() or "1"
                        try:
                            po = linked_pos[int(p_choice) - 1]
                        except Exception:
                            po = linked_pos[0]
                        po_id = po.purchase_order_id
                        active_po_id = po_id
                    else:
                        print(f"  [ERROR] Purchase Order or Sales Order '{po_id}' not found.")
                        continue

                po_items = db.scalars(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == po.purchase_order_id)).all()
                sup_record = db.scalar(select(Supplier).where(Supplier.supplier_id == po.supplier_id))
                trust_str = f"{sup_record.trust_score:.1f} / 100" if (sup_record and sup_record.trust_score is not None) else "N/A"

                print("\n  " + "=" * 70)
                print(f"  PURCHASE ORDER DETAILS & SUPPLIER CAPACITY SUMMARY:")
                print(f"  • PO ID               : {po.purchase_order_id}")
                print(f"  • Parent Sales Order  : {po.sales_order_id or 'N/A'}")
                print(f"  • Supplier Name       : {po.supplier_name} (ID: {po.supplier_id}) | Trust Index: {trust_str}")
                print(f"  • Current PO Status   : {po.status}")

                if po_items:
                    print(f"\n  LINE ITEMS INCLUDED IN THIS PO:")
                    for idx_item, item in enumerate(po_items, 1):
                        sm_rec = db.scalar(select(SupplierMaterial).where(SupplierMaterial.supplier_id == po.supplier_id, SupplierMaterial.material_id == item.material_id))
                        cap_val = sm_rec.maximum_capacity if (sm_rec and sm_rec.maximum_capacity) else 1000
                        lead_time_val = sm_rec.lead_time if (sm_rec and sm_rec.lead_time is not None) else 4
                        u_price = float(item.unit_price) if item.unit_price else 0.0
                        tot_price = float(item.total_price) if item.total_price else round(item.quantity * u_price, 2)
                        print(f"     [{idx_item}] Material : '{item.material_name}' (ID: {item.material_id})")
                        print(f"         • Quantity Ordered  : {item.quantity:,} units")
                        print(f"         • Unit Price        : ${u_price:,.2f} / unit")
                        print(f"         • Total Item Cost   : ${tot_price:,.2f}")
                        print(f"         • Standard Lead Time: {lead_time_val} business days")
                        print(f"         • Supplier Capacity : {cap_val:,} units max capacity")
                else:
                    print("  • Line Items          : No line items found.")

                if po.counter_proposal_notes:
                    print(f"  • Current Notes       : \"{po.counter_proposal_notes}\"")
                print("  " + "=" * 70)

                if po.status == "Rejected":
                    print(f"\n  [NOTICE] Purchase Order '{po.purchase_order_id}' has already been REJECTED (Supplier / Admin side).")
                    print(f"  👉 Recommended Next Step: Select Option [3] in the main menu to automatically re-allocate Purchase Orders to top alternative suppliers!")
                    continue
                elif po.status == "Accepted":
                    print(f"\n  [NOTICE] Purchase Order '{po.purchase_order_id}' has already been ACCEPTED (Supplier / Admin side).")
                    print(f"  👉 Recommended Next Step: Select Option [6] to calculate ML Risk Predictions or Option [8] for KPI Scorecards!")
                    continue

                print("\nChoose Supplier Action:")
                print("  [A] Accept Order as-is")
                print("  [B] Submit Counter Proposal (Request Extra Delivery Days)")
                print("  [C] Reject Order")
                sub_choice = input("Option (A/B/C) [Default: B]: ").strip().upper() or "B"

                if sub_choice == "A":
                    res = supplier_accept_po(db, po_id)
                    print(f"\n  [SUPPLIER ACCEPTED] {res.get('message')}")
                    print(f"  👉 Recommended Next Step: Select Option [6] to calculate ML Risk Predictions or Option [8] for KPI Scorecards!")
                elif sub_choice == "C":
                    res = supplier_reject_po(db, po_id, reason="Supplier factory maintenance")
                    print(f"\n  [SUPPLIER REJECTED] {res.get('message')}")
                    print(f"  👉 Recommended Next Step: Select Option [3] to re-allocate Purchase Orders to top alternative suppliers!")
                else:
                    delay_days_input = input("Enter Extra Delivery Days Requested [Default: 5]: ").strip() or "5"
                    try:
                        extra_days = int(delay_days_input)
                    except ValueError:
                        extra_days = 5

                    price_input = input("Enter Proposed Unit Price Override (Press Enter to keep current): ").strip()
                    proposed_price = None
                    if price_input:
                        try:
                            proposed_price = float(price_input)
                        except ValueError:
                            proposed_price = None

                    reason_input = input(f"Enter Reason Note [Default: machine breakdown (+{extra_days} days)]: ").strip()
                    note = reason_input or f"there is a problem with our machine ({extra_days} extra delivery days requested)"

                    res = supplier_counter_proposal(
                        db,
                        po_id,
                        proposed_delivery_date=date.today(),
                        proposed_unit_price=proposed_price,
                        notes=note
                    )
                    print(f"\n  [COUNTER PROPOSAL SUBMITTED] Supplier requested +{extra_days} days delay.")
                    if proposed_price:
                        print(f"  Proposed Unit Price Adjustment: ${proposed_price:,.2f} / unit")
                    print(f"  Reason: \"{note}\"")
                    print(f"  PO Status updated to: 'Counter Proposed'")
                    print(f"  👉 Recommended Next Step: Select Option [5] for Admin Review to accept or reject counter proposals!")

            elif choice == "5":
                print("\n--- [STEP 5] ADMIN REVIEW COUNTER PROPOSAL ---")
                so_prompt = f" [{active_so_id}]" if active_so_id else ""
                input_id = input(f"Enter Sales Order ID (or Purchase Order ID){so_prompt} (Press Enter to use default): ").strip()
                target_id = input_id if input_id else active_so_id

                if not target_id:
                    print("  [ERROR] No active Sales Order or PO found. Please run Option [1] or Option [3] first.")
                    continue

                # Check if target_id is a Purchase Order directly
                po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == target_id))

                if not po:
                    # Treat target_id as Sales Order ID (e.g. SO0204)
                    linked_pos = db.scalars(select(PurchaseOrder).where(PurchaseOrder.sales_order_id == target_id)).all()
                    if not linked_pos:
                        print(f"  [ERROR] No Purchase Orders found for Sales Order / PO ID '{target_id}'.")
                        continue

                    print(f"\n  Sales Order '{target_id}' has {len(linked_pos)} associated Purchase Order(s):")
                    
                    counter_pos = [p for p in linked_pos if p.status == "Counter Proposed"]
                    normal_pos = [p for p in linked_pos if p.status != "Counter Proposed"]

                    print("\n  " + "=" * 70)
                    if counter_pos:
                        print("  [COUNTER OFFER PURCHASE ORDERS - AWAITING ADMIN REVIEW]:")
                        for idx_p, p in enumerate(counter_pos, 1):
                            notes_str = p.counter_proposal_notes or "No notes"
                            price_str = f" | Proposed Price: ${p.proposed_unit_price:,.2f}/unit" if p.proposed_unit_price else ""
                            print(f"     [{idx_p}] PO ID: {p.purchase_order_id} | Supplier: {p.supplier_name}{price_str}")
                            print(f"         └── Status: {p.status} | Notes: \"{notes_str}\"")
                    else:
                        print("  [NOTICE] No Counter Offer POs awaiting review for this Sales Order.")

                    if normal_pos:
                        print("\n  [NORMAL PURCHASE ORDERS]:")
                        for idx_p, p in enumerate(normal_pos, len(counter_pos) + 1):
                            print(f"     [{idx_p}] PO ID: {p.purchase_order_id} | Supplier: {p.supplier_name} | Status: {p.status} (Normal)")

                    print("  " + "=" * 70)

                    all_pos = counter_pos + normal_pos
                    default_choice_idx = 1 if counter_pos else 1
                    p_choice = input(f"\n  Select Purchase Order to Review (1-{len(all_pos)}) [Default: {default_choice_idx}]: ").strip() or str(default_choice_idx)
                    
                    try:
                        po = all_pos[int(p_choice) - 1]
                    except Exception:
                        po = all_pos[0]

                po_id = po.purchase_order_id
                active_po_id = po_id

                po_items = db.scalars(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == po.purchase_order_id)).all()
                sup_record = db.scalar(select(Supplier).where(Supplier.supplier_id == po.supplier_id))
                trust_str = f"{sup_record.trust_score:.1f} / 100" if (sup_record and sup_record.trust_score is not None) else "N/A"

                print("\n  " + "=" * 70)
                print(f"  SELECTED PURCHASE ORDER SUMMARY FOR ADMIN REVIEW:")
                print(f"  • PO ID               : {po.purchase_order_id}")
                print(f"  • Parent Sales Order  : {po.sales_order_id or 'N/A'}")
                print(f"  • Supplier Name       : {po.supplier_name} (ID: {po.supplier_id}) | Trust Index: {trust_str}")
                print(f"  • Current Status      : {po.status}")

                if po_items:
                    print(f"\n  LINE ITEMS INCLUDED IN THIS PO:")
                    for idx_item, item in enumerate(po_items, 1):
                        sm_rec = db.scalar(select(SupplierMaterial).where(SupplierMaterial.supplier_id == po.supplier_id, SupplierMaterial.material_id == item.material_id))
                        cap_val = sm_rec.maximum_capacity if (sm_rec and sm_rec.maximum_capacity) else 1000
                        u_price = float(item.unit_price) if item.unit_price else 0.0
                        tot_price = float(item.total_price) if item.total_price else round(item.quantity * u_price, 2)
                        print(f"     [{idx_item}] Material : '{item.material_name}' (ID: {item.material_id})")
                        print(f"         • Quantity Ordered  : {item.quantity:,} units")
                        print(f"         • Unit Price        : ${u_price:,.2f} / unit")
                        print(f"         • Total Item Cost   : ${tot_price:,.2f}")
                        print(f"         • Supplier Capacity : {cap_val:,} units max capacity")
                else:
                    print("  • Line Items          : No line items found.")

                if po.proposed_unit_price:
                    print(f"  • Proposed Unit Price : ${po.proposed_unit_price:,.2f} / unit")
                print(f"  • Counter Proposal Notes: \"{po.counter_proposal_notes or 'None'}\"")
                print("  " + "=" * 70)

                if po.status != "Counter Proposed":
                    print(f"\n  [NOTICE] Purchase Order '{po.purchase_order_id}' is currently in '{po.status}' status (Normal PO).")
                    print("  Admin review action is only applicable to 'Counter Proposed' offers.")
                    continue

                admin_action = input("\nAdmin Action:\n  [A] Approve Counter Proposal (+Extra Days / Price Adjustment)\n  [R] Reject Counter Proposal & Re-assign Supplier\nChoose Option (A/R) [Default: A]: ").strip().upper() or "A"

                try:
                    if admin_action == "A":
                        res = admin_accept_counter_proposal(db=db, purchase_order_id=po_id)
                        print(f"\n  [ADMIN APPROVED] {res.get('message')}")
                        print(f"  Purchase Order Status: Accepted (Delivery date & pricing updated in system!)")
                    else:
                        res = admin_reject_counter_proposal(db=db, purchase_order_id=po_id)
                        print(f"\n  [ADMIN REJECTED] {res.get('message')}")
                        print(f"  👉 NEXT STEP: Select Option [3] in the main menu to automatically re-allocate Purchase Orders to top alternative suppliers!")
                except Exception as err:
                    print(f"\n  [ERROR] Action failed: {err}")

            elif choice == "6":
                print("\n--- [STEP 6] CALCULATING MULTI-MODEL ML ORDER RISK ---")
                so_id = prompt_for_so_id(active_so_id, db)
                active_so_id = so_id

                so_rec = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == so_id))
                prod_name = so_rec.product_name if so_rec else "Finished Good"
                ord_qty = so_rec.order_quantity if so_rec else 1

                risk = evaluate_order_risk(so_id, db)
                overall_score_int = int(round(risk.overall_risk))
                supply_risk_int = int(round(risk.supply_risk))
                prod_risk_int = int(round(risk.production_risk))

                # Calculate Procurement Cost from POs or Estimated Shortages
                # Calculate Full Order BOM Raw Material Cost for the complete Sales Order Quantity
                boms_items = db.scalars(select(BOM).where(BOM.product_id == so_rec.product_id)).all() if so_rec else []
                bom_unit_mat_cost = 0.0
                for b in boms_items:
                    sm = db.scalar(select(SupplierMaterial).where(SupplierMaterial.material_id == b.material_id))
                    u_mat_p = float(sm.unit_price) if (sm and sm.unit_price) else 3.50
                    qty_req = getattr(b, 'quantity_required', getattr(b, 'quantity', 1))
                    bom_unit_mat_cost += (qty_req * u_mat_p)

                full_order_bom_cost = round(bom_unit_mat_cost * ord_qty, 2) if bom_unit_mat_cost > 0 else (ord_qty * 8.38)

                # Calculate Active Issued PO Cost
                po_items = db.scalars(
                    select(PurchaseOrderItem)
                    .join(PurchaseOrder, PurchaseOrderItem.purchase_order_id == PurchaseOrder.purchase_order_id)
                    .where(PurchaseOrder.sales_order_id == so_id, PurchaseOrder.status != "Rejected")
                ).all()
                issued_po_cost = sum(float(p.total_price) if p.total_price else (p.quantity * float(p.unit_price)) for p in po_items)
                
                # Use Full BOM cost if issued POs don't cover full order quantity
                procurement_cost = max(full_order_bom_cost, issued_po_cost) if issued_po_cost > 0 else full_order_bom_cost

                prod_rec = db.scalar(select(Product).where(Product.product_id == so_rec.product_id)) if so_rec else None
                unit_sell_price = float(prod_rec.unit_price) if (prod_rec and prod_rec.unit_price) else 150.0
                total_sales_value = float(getattr(so_rec, 'total_amount', ord_qty * unit_sell_price) or (ord_qty * unit_sell_price))
                revenue_val = float(risk.revenue_at_risk)
                expected_profit = total_sales_value - procurement_cost

                print(f"\n  Evaluated Sales Order: {so_id}")
                print(f"  Product Name Ordered : '{prod_name}' (Product ID: {so_rec.product_id if so_rec else 'PROD-P200'})")
                print(f"  Order Quantity       : {ord_qty:,} units")
                print(f"  Risk Assessment ID   : {risk.risk_id}")
                print(f"  Overall Order Risk   : {overall_score_int} / 100 ({risk.risk_level} Risk Level)")
                print(f"  Supply Risk Score    : {supply_risk_int} / 100")
                print(f"  Production Risk      : {prod_risk_int} / 100")
                print(f"  Calculated Delay     : {risk.delay_days} Days")
                print(f"  Root Cause Analysis  : {risk.root_cause}")

                print(f"\n  FINANCIAL & PROFIT SUMMARY FOR '{prod_name}':")
                print(f"  • Product Ordered                   : '{prod_name}' ({ord_qty:,} units)")
                print(f"  • Total Sales Revenue               : ${total_sales_value:,.2f} ({ord_qty:,} units @ ${unit_sell_price:,.2f}/unit selling price)")
                print(f"  • Full Order Raw Material Cost (BOM): ${full_order_bom_cost:,.2f} (${bom_unit_mat_cost:.2f} raw materials per unit x {ord_qty:,} units)")
                if issued_po_cost > 0:
                    unallocated_po_cost = max(0.0, full_order_bom_cost - issued_po_cost)
                    print(f"  • Currently Issued PO Cost         : ${issued_po_cost:,.2f} (Active supplier Purchase Orders issued so far)")
                    if unallocated_po_cost > 0:
                        print(f"  • Unallocated Material PO Balance  : ${unallocated_po_cost:,.2f} (Remaining raw material shortages pending PO issue)")
                print(f"  • Projected Net Factory Profit      : ${expected_profit:,.2f} [Formula: Revenue (${total_sales_value:,.2f}) - Raw Material Cost (${procurement_cost:,.2f})]")
                
                if risk.revenue_at_risk == 0:
                    print(f"  • Revenue at Risk ($)               : $0.00 at risk (All materials in stock / production on schedule)")
                else:
                    print(f"  • Revenue at Risk ($)               : ${risk.revenue_at_risk:,.2f} at risk due to a {risk.delay_days}-day delay")
                print(f"  Simple Advice                       : {risk.recommendation}")
                print(f"\n  👉 Recommended Next Step: Select Option [7] to chat live with AI Advisor or Option [8] for KPI Scorecards!")

            elif choice == "7":
                print("\n--- [STEP 7] CHAT LIVE WITH AI ADVISOR ---")
                print("  • Purpose: Interactive AI Supply Chain Advisor (Groq LLM) with full real-time order & risk context.")
                so_id = prompt_for_so_id(active_so_id, db)
                active_so_id = so_id

                print(f"\n[AI Chatbot active for Order Context: {so_id}]")
                print("Type 'exit' to return to main menu.\n")

                while True:
                    q = input("You: ").strip()
                    if q.lower() in ["exit", "back", "menu", "q"]:
                        break
                    if not q:
                        continue

                    res = llm_answer_question(question=q, sales_order_id=so_id, session_id=session_id, db=db)
                    print(f"\nAI Advisor:\n{res['answer']}\n")
                print(f"  👉 Recommended Next Step: Select Option [8] to view Executive Manufacturing KPI Scorecards!")

            elif choice == "8":
                print("\n--- [STEP 8] EXECUTIVE MANUFACTURING KPI SCORECARD ---")
                print("  • Purpose: Plant-wide operational metrics (OTIF %, Revenue at Risk, Supplier Trust, Delay Days).")
                kpis = calculate_executive_kpis(db)

                print("\n" + "=" * 75)
                print("         MRIP EXECUTIVE MANUFACTURING KPI SCORECARD")
                print("=" * 75)
                print(f"\n  [1] ON-TIME DELIVERY RATE (OTIF %): {kpis['otif_rate_percent']}%")
                print(f"      -> Rationale: {kpis['otif_explanation']}")

                print(f"\n  [2] TOTAL REVENUE AT RISK ($): ${kpis['total_revenue_at_risk']:,.2f}")
                print(f"      -> Rationale: {kpis['revenue_explanation']}")

                print(f"\n  [3] AVERAGE SUPPLIER TRUST INDEX: {kpis['average_supplier_trust_score']} / 100")
                print(f"      -> Rationale: {kpis['trust_explanation']}")

                print(f"\n  [4] INVENTORY STOCKOUT RISK (%): {kpis['stockout_risk_percent']}%")
                print(f"      -> Rationale: {kpis['stockout_explanation']}")

                print(f"\n  [5] AVERAGE DELIVERY DELAY: {kpis['average_delay_days']} Days")
                print(f"      -> Rationale: {kpis['delay_explanation']}")

                rd = kpis['risk_distribution']
                print(f"\n  [6] ML RISK LEVEL DISTRIBUTION:")
                print(f"      -> Low Risk: {rd['low']} orders | Medium Risk: {rd['medium']} orders | High Risk: {rd['high']} orders | Critical Risk: {rd['critical']} orders")
                print("=" * 75)
                print(f"  👉 Recommended Next Step: Select Option [10] to inspect warehouse inventory levels or Option [11] for system alerts!")

            elif choice == "9":
                print("\n--- RESET DATABASE SEED DATA & CLEANUP TEST ORDERS ---")
                print("  • Purpose: Cleanses test sales orders, POs, risk assessments, and resets warehouse inventory.")
                print("  Select Reset Option:")
                print("    [1] Clean Up All Test Sales Orders & Purchase Orders (Wipe Test Transactions)")
                print("    [2] Full Database Seed & Master Catalog Reset")
                reset_choice = input("  Choose Option (1/2) [Default: 1]: ").strip() or "1"

                try:
                    so_count = db.query(SalesOrder).count()
                    po_count = db.query(PurchaseOrder).count()
                    poi_count = db.query(PurchaseOrderItem).count()
                    risk_count = db.query(RiskAssessment).count()
                    notif_count = db.query(Notification).count()

                    db.query(Notification).delete()
                    db.query(RiskAssessment).delete()
                    db.query(PurchaseOrderItem).delete()
                    db.query(PurchaseOrder).delete()
                    db.query(SalesOrder).delete()

                    inventories = db.query(Inventory).all()
                    for inv in inventories:
                        inv.reserved_stock = 0
                        inv.available_stock = inv.current_stock

                    db.commit()

                    if reset_choice == "2":
                        seed_demo_catalog(db)

                    print(f"\n  [DATABASE CLEANUP SUCCESSFUL]")
                    print(f"  • Deleted {so_count} Test Sales Orders")
                    print(f"  • Deleted {po_count} Test Purchase Orders & {poi_count} PO Line Items")
                    print(f"  • Deleted {risk_count} Risk Assessments & {notif_count} System Notifications")
                    print(f"  • Reset all Warehouse Inventory Reserved Stock to 0 (Available = Current Stock)")
                    print(f"  👉 Recommended Next Step: Select Option [1] to place a fresh new Sales Order!")
                except Exception as err:
                    db.rollback()
                    print(f"  [ERROR] Reset failed: {err}")

            elif choice == "10":
                print("\n--- [STEP 10] WAREHOUSE INVENTORY & STOCK LEVELS ---")
                print("  • Purpose: Live stock levels for all raw materials with low stock and out-of-stock alerts.")
                inv_items = db.query(Inventory).all()

                # Identify Low Stock & Out of Stock items
                low_stock_items = [i for i in inv_items if i.inventory_status.lower() in ["low stock", "out of stock"] or i.available_stock <= 20]

                print("\n  " + "=" * 85)
                print(f"  🚨 INVENTORY LOW STOCK WARNINGS & ALERTS ({len(low_stock_items)} MATERIALS AT RISK)")
                print("  " + "=" * 85)

                if low_stock_items:
                    print("  The following raw materials are below safe reorder thresholds and require replenishment:\n")
                    for l_item in low_stock_items[:15]:
                        status_flag = "🔴 OUT OF STOCK" if l_item.available_stock == 0 else "⚠️ LOW STOCK"
                        print(f"  • {l_item.material_name:<28} | Available: {l_item.available_stock:>4} units | Reserved: {l_item.reserved_stock:>4} units | [{status_flag}]")
                    if len(low_stock_items) > 15:
                        print(f"  ... and {len(low_stock_items) - 15} more low stock materials flagged!")
                    print("\n  [SYSTEM ACTION]: Low stock notifications logged to database for Procurement Admin.")
                else:
                    print("  [ALL CLEAR] All warehouse raw materials are currently at healthy stock levels.")
                print("  " + "=" * 85)

                print(f"\nTracked Inventory Stock Table ({len(inv_items)} Material Items):")
                print("=" * 85)
                print(f"{'Material Name':<30} | {'Current':<8} | {'Reserved':<8} | {'Available':<9} | {'Alert Status':<18}")
                print("-" * 85)
                for item in inv_items[:35]:  # Show top 35 items
                    flag = "🔴 OUT OF STOCK" if item.available_stock == 0 else ("⚠️ LOW STOCK" if item.inventory_status.lower() == "low stock" or item.available_stock <= 20 else "🟢 HEALTHY")
                    print(f"{item.material_name:<30} | {item.current_stock:<8} | {item.reserved_stock:<8} | {item.available_stock:<9} | {flag:<18}")
                if len(inv_items) > 35:
                    print(f"... and {len(inv_items) - 35} more material items in inventory.")
                print("=" * 85)
                print(f"  👉 Recommended Next Step: Select Option [11] to view system notifications or Option [2] for order BOM checks!")

            elif choice == "11":
                print("\n--- [STEP 11] ADMIN SYSTEM NOTIFICATIONS & RISK ALERTS ---")
                print("  • Purpose: Central notification hub displaying DB risk notifications & low stock alerts.")
                
                # Fetch DB notifications
                db_notifs = db.query(Notification).all()
                inv_items = db.query(Inventory).all()
                low_stock_items = [i for i in inv_items if i.inventory_status.lower() in ["low stock", "out of stock"] or i.available_stock <= 20]

                print("\n  " + "=" * 85)
                print(f"  🔔 SYSTEM NOTIFICATION CENTER ({len(db_notifs)} Risk Alerts + {len(low_stock_items)} Low Stock Warnings)")
                print("  " + "=" * 85)

                if db_notifs:
                    print(f"\n  [ORDER & PURCHASE RISK NOTIFICATIONS]:")
                    print(f"  {'Notif ID':<10} | {'PO ID':<10} | {'Status':<8} | {'Notification Message'}")
                    print("  " + "-" * 80)
                    for n in db_notifs[:10]:
                        print(f"  {n.notification_id:<10} | {n.purchase_order_id:<10} | {n.status:<8} | {n.message}")
                    if len(db_notifs) > 10:
                        print(f"  ... and {len(db_notifs) - 10} more order risk notifications.")
                
                if low_stock_items:
                    print(f"\n  [AUTOMATIC WAREHOUSE LOW STOCK NOTIFICATIONS]:")
                    for idx_l, l_item in enumerate(low_stock_items[:10], 1):
                        alert_type = "CRITICAL OUT OF STOCK" if l_item.available_stock == 0 else "WARNING LOW STOCK"
                        print(f"   [{idx_l:02d}] Material: '{l_item.material_name}' | Available: {l_item.available_stock} units | Status: {alert_type}")
                    if len(low_stock_items) > 10:
                        print(f"   ... and {len(low_stock_items) - 10} more low stock notifications pending admin re-order.")
                
                if not db_notifs and not low_stock_items:
                    print("\n  [ALL CLEAR] No unread notifications or critical stock alerts in the system!")

                print("  " + "=" * 85)
                print(f"  👉 Recommended Next Step: Select Option [6] to run ML Risk assessment or Option [7] to consult the AI Advisor!")

            elif choice == "12":
                print("\nExiting MRIP Dynamic Test CLI. Goodbye!\n")
                sys.exit(0)

            else:
                print("  [ERROR] Invalid choice! Please select 1-12.")

        finally:
            db.close()


if __name__ == "__main__":
    main()
