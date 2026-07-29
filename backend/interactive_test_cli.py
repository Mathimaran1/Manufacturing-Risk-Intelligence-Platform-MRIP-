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
    BOM, SalesOrder, PurchaseOrder, PurchaseOrderItem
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

    m1 = db.query(Material).filter_by(material_id="MAT-W201").first()
    if not m1:
        m1 = Material(material_id="MAT-W201", material_name="Oak Wood Planks", category="Raw Wood", unit="Plank", unit_cost=15.00, reorder_level=20, safety_stock=10)
        db.add(m1)

    m2 = db.query(Material).filter_by(material_id="MAT-M202").first()
    if not m2:
        m2 = Material(material_id="MAT-M202", material_name="Steel Leg Frames", category="Hardware", unit="Pair", unit_cost=25.00, reorder_level=10, safety_stock=5)
        db.add(m2)

    db.commit()

    b1 = db.query(BOM).filter_by(bom_id="BOM-200-1").first()
    if not b1:
        b1 = BOM(bom_id="BOM-200-1", product_id="PROD-P200", material_id="MAT-W201", quantity_required=2, product_name="Smart Executive Desk", material_name="Oak Wood Planks")
        db.add(b1)

    b2 = db.query(BOM).filter_by(bom_id="BOM-200-2").first()
    if not b2:
        b2 = BOM(bom_id="BOM-200-2", product_id="PROD-P200", material_id="MAT-M202", quantity_required=1, product_name="Smart Executive Desk", material_name="Steel Leg Frames")
        db.add(b2)

    # Ensure any extra products missing BOM entries get a default BOM assigned
    no_bom_prods = db.query(Product).all()
    for idx, p in enumerate(no_bom_prods, 1):
        has_bom = db.query(BOM).filter_by(product_id=p.product_id).first()
        if not has_bom:
            db.add(BOM(
                bom_id=f"BOM-G{idx:03d}",
                product_id=p.product_id,
                material_id="MAT-W201",
                quantity_required=1.0,
                product_name=p.product_name,
                material_name="Oak Wood Planks"
            ))

    inv1 = db.query(Inventory).filter_by(inventory_id="INV-I201").first()
    if not inv1:
        inv1 = Inventory(inventory_id="INV-I201", material_id="MAT-W201", material_name="Oak Wood Planks", current_stock=5, reserved_stock=0, available_stock=5, inventory_status="Low Stock")
        db.add(inv1)

    inv2 = db.query(Inventory).filter_by(inventory_id="INV-I202").first()
    if not inv2:
        inv2 = Inventory(inventory_id="INV-I202", material_id="MAT-M202", material_name="Steel Leg Frames", current_stock=100, reserved_stock=0, available_stock=100, inventory_status="Normal")
        db.add(inv2)

    sup = db.query(Supplier).filter_by(supplier_id="SUP-S201").first()
    if not sup:
        sup = Supplier(supplier_id="SUP-S201", supplier_name="TimberCraft Co", status="Active", trust_score=95.0, city="Portland", country="USA")
        db.add(sup)
        sm = SupplierMaterial(supplier_material_id="SM-S201-1", supplier_id="SUP-S201", material_id="MAT-W201", supplier_name="TimberCraft Co", material_name="Oak Wood Planks", unit_price=18.00, lead_time=4, maximum_capacity=1000)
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
    print(f"  [6] Calculate Multi-Model ML Risk (99.4% Accuracy)")
    print(f"  [7] Chat Live with AI Advisor")
    print(f"  [8] View Executive Manufacturing KPI Scorecard (Human Stories)")
    print(f"  [9] Reset Database Seed Data")
    print(f"  [10] Exit CLI")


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
        choice = input("\nEnter choice (1-10): ").strip()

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

                active_so_id = so_id
                print(f"\n  [SUCCESS] Placed Sales Order '{so_id}' for {qty} units of '{selected_prod.product_name}'!")
                print(f"  Sales Order '{so_id}' set as active context.")

            elif choice == "2":
                print("\n--- [STEP 2] BOM & WAREHOUSE INVENTORY SHORTAGE CHECK ---")
                so_id = prompt_for_so_id(active_so_id, db)
                active_so_id = so_id

                res = process_sales_order_logic(so_id, db)
                print(f"\n  Sales Order Status: {res.get('status')}")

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
                    else:
                        print("\n  [SUCCESS] Inventory stock is sufficient! Materials reserved for production.")

            elif choice == "3":
                print("\n--- [STEP 3] SUPPLIER SELECTION & PURCHASE ORDER ALLOCATION ---")
                so_id = prompt_for_so_id(active_so_id, db)
                active_so_id = so_id

                so_record = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == so_id))
                product_id = so_record.product_id if so_record else "PRD0001"
                product_name = so_record.product_name if so_record else "Product"

                res = process_sales_order_logic(so_id, db)
                shortages = res.get("shortages", [])

                if not shortages:
                    print(f"\n  [NOTICE] No shortages for Sales Order '{so_id}'. Materials are in warehouse stock.")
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
                            print(f"\n  [CAPACITY DEFICIT ALERT] All pre-qualified suppliers for '{mat_name}' are at 100% capacity limit (0 units remaining).")
                            print(f"  [ACTION REQUIRED] Please onboard a new supplier or negotiate emergency overtime in Option [4]!")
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

                                        print(f"\n  [DUAL-TRANCHE SUCCESS] Issued 2 Separate POs to {selected_sup['supplier_name']}:")
                                        print(f"     -> PO #1 '{po1_id}': {max_cap:,} units @ ${std_price}/unit (Status: ACCEPTED - Delivery On-Time in {std_lead} days)")
                                        print(f"     -> PO #2 '{po2_id}': {ot_qty:,} units @ ${ot_price}/unit (Status: COUNTER PROPOSED - Overtime Delay: +{ot_delay} days)")
                                        print(f"     -> Total Overtime Cost Premium: +${diff_cost:,.2f} (Standard: ${std_cost:,.2f} vs Overtime: ${ot_cost:,.2f})")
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
                            unallocated = needed_qty
                            auto_issued_count = 0

                            for sup in suppliers:
                                if unallocated <= 0:
                                    break
                                
                                max_cap = sup.get("maximum_capacity", unallocated) or unallocated
                                if max_cap <= 0:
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
                                print(f"     -> [AUTO ALLOCATED] Issued PO '{po_id}' to '{sup['supplier_name']}' for {qty_to_alloc:,} units (Price: ${sup['unit_price']}/unit)")

                            if unallocated == 0:
                                print(f"\n  [SUCCESS] Automatically allocated 100% of {needed_qty:,} units across {auto_issued_count} Purchase Order(s)!")
                            else:
                                print(f"\n  [PARTIAL ALLOCATION] Automatically allocated {needed_qty - unallocated:,} units across {auto_issued_count} Purchase Order(s).")
                                print(f"  [CAPACITY DEFICIT] Remaining unallocated shortage: {unallocated:,} units (All available supplier capacity exhausted!).")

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
                        u_price = float(item.unit_price) if item.unit_price else 0.0
                        tot_price = float(item.total_price) if item.total_price else round(item.quantity * u_price, 2)
                        print(f"     [{idx_item}] Material : '{item.material_name}' (ID: {item.material_id})")
                        print(f"         • Quantity Ordered  : {item.quantity:,} units")
                        print(f"         • Unit Price        : ${u_price:,.2f} / unit")
                        print(f"         • Total Item Cost   : ${tot_price:,.2f}")
                        print(f"         • Supplier Capacity : {cap_val:,} units max capacity")
                else:
                    print("  • Line Items          : No line items found.")

                if po.counter_proposal_notes:
                    print(f"  • Current Notes       : \"{po.counter_proposal_notes}\"")
                print("  " + "=" * 70)

                print("\nChoose Supplier Action:")
                print("  [A] Accept Order as-is")
                print("  [B] Submit Counter Proposal (Request Extra Delivery Days)")
                print("  [C] Reject Order")
                sub_choice = input("Option (A/B/C) [Default: B]: ").strip().upper() or "B"

                if sub_choice == "A":
                    res = supplier_accept_po(db, po_id)
                    print(f"\n  [SUPPLIER ACCEPTED] {res.get('message')}")
                elif sub_choice == "C":
                    res = supplier_reject_po(db, po_id, reason="Supplier factory maintenance")
                    print(f"\n  [SUPPLIER REJECTED] {res.get('message')}")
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
                po_items = db.scalars(
                    select(PurchaseOrderItem)
                    .join(PurchaseOrder, PurchaseOrderItem.purchase_order_id == PurchaseOrder.purchase_order_id)
                    .where(PurchaseOrder.sales_order_id == so_id, PurchaseOrder.status != "Rejected")
                ).all()
                procurement_cost = sum(float(p.total_price) if p.total_price else (p.quantity * float(p.unit_price)) for p in po_items)
                if procurement_cost == 0:
                    res_logic = process_sales_order_logic(so_id, db)
                    procurement_cost = sum(s.get('est_total_price', 0.0) for s in res_logic.get('shortages', []))

                revenue_val = float(risk.revenue_at_risk)
                projected_profit = revenue_val - procurement_cost

                print(f"\n  Evaluated Sales Order: {so_id}")
                print(f"  Product Ordered    : '{prod_name}' (Quantity: {ord_qty:,} units)")
                print(f"  Risk Assessment ID : {risk.risk_id}")
                print(f"  Overall Order Risk : {overall_score_int} / 100 ({risk.risk_level} Risk Level)")
                print(f"  Supply Risk Score  : {supply_risk_int} / 100")
                print(f"  Production Risk    : {prod_risk_int} / 100")
                print(f"  Calculated Delay   : {risk.delay_days} Days")
                print(f"  Root Cause Analysis: {risk.root_cause}")
                
                print(f"\n  FINANCIAL & PROFIT SUMMARY:")
                print(f"  • Total Customer Payment (Money In) : ${revenue_val:,.2f} (Revenue at risk if delayed)")
                print(f"  • Raw Material Bills (Money Out)    : ${procurement_cost:,.2f} (Total supplier purchasing cost)")
                print(f"  • Net Factory Profit (Money Kept)   : ${projected_profit:,.2f} [Formula: Net Profit = Money In (${revenue_val:,.2f}) - Money Out (${procurement_cost:,.2f})]")
                
                if risk.revenue_at_risk == 0:
                    print(f"  • Financial Risk Status             : $0.00 at risk because all materials are in warehouse stock and production is on schedule (No delay penalties).")
                else:
                    print(f"  • Financial Risk Status             : ${risk.revenue_at_risk:,.2f} at risk due to a {risk.delay_days}-day delay.")
                print(f"  Simple Advice                       : {risk.recommendation}")

            elif choice == "7":
                print("\n--- [STEP 7] CHAT LIVE WITH AI ADVISOR ---")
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

            elif choice == "8":
                print("\n--- [STEP 8] EXECUTIVE MANUFACTURING KPI SCORECARD ---")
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

            elif choice == "9":
                print("\n--- RESET DATABASE SEED DATA ---")
                seed_demo_catalog(db)
                print("  [SUCCESS] Product Catalog & Database tables seeded and ready!")

            elif choice == "10":
                print("\nExiting MRIP Dynamic Test CLI. Goodbye!\n")
                sys.exit(0)

            else:
                print("  [ERROR] Invalid choice! Please select 1-10.")

        finally:
            db.close()


if __name__ == "__main__":
    main()
