# ==============================================================================
# MRIP - Business Process Logic Module
# Purpose: Main automated workflow for processing a Sales Order,
#          BOM requirement calculation, inventory reservation, and supplier recommendations.
# ==============================================================================

import uuid
from datetime import date, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.models import (
    SalesOrder, BOM, Inventory, SupplierMaterial, Supplier,
    PurchaseOrder, PurchaseOrderItem, Material, SalesOrderReservation
)


def _claim_for_order(db: Session, sales_order_id: str, material_id: str, quantity: int) -> None:
    """
    Records that `quantity` units of `material_id` were claimed specifically
    for `sales_order_id`, on top of Inventory.reserved_stock's shared total.
    This is the only place that can answer "how much of this material does
    THIS order actually have," since the shared counter can't.
    """
    if quantity <= 0:
        return
    rec = db.scalar(
        select(SalesOrderReservation).where(
            SalesOrderReservation.sales_order_id == sales_order_id,
            SalesOrderReservation.material_id == material_id,
        )
    )
    if rec:
        rec.quantity_reserved += quantity
    else:
        db.add(SalesOrderReservation(
            sales_order_id=sales_order_id,
            material_id=material_id,
            quantity_reserved=quantity,
        ))


def _reserved_for_order(db: Session, sales_order_id: str, material_id: str) -> int:
    """Reads this order's own claim from the ledger — see _claim_for_order."""
    rec = db.scalar(
        select(SalesOrderReservation).where(
            SalesOrderReservation.sales_order_id == sales_order_id,
            SalesOrderReservation.material_id == material_id,
        )
    )
    return rec.quantity_reserved if rec else 0


def receive_purchase_order_stock(db: Session, purchase_order_id: str) -> None:
    """Adds a PO's ordered quantity to warehouse stock once it's Accepted —
    materials arriving is what actually replenishes current_stock; nothing
    else in the app increases it, so reservations only ever depleted it.

    Landing in the shared available_stock pool alone isn't enough: this PO
    exists because a specific sales order had a shortage, so that same order
    gets first claim on the stock it caused to be ordered — otherwise the
    newly-arrived material just sits in the general pool and any other order
    could claim it first, leaving the original one waiting indefinitely even
    though its own procurement already arrived.
    """
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchase_order_id))

    items = db.scalars(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == purchase_order_id)).all()
    for item in items:
        inventory_record = db.scalar(select(Inventory).where(Inventory.material_id == item.material_id))
        if not inventory_record:
            continue
        inventory_record.current_stock += item.quantity
        inventory_record.available_stock += item.quantity

        # This PO's own quantity belongs to whichever order caused it to be
        # issued — claim exactly that amount back out of the pool for that
        # order now, rather than leaving it for whichever order happens to
        # be evaluated next. Each PO is only ever received once, so this
        # can't double-reserve across repeated calls.
        claim_qty = min(item.quantity, inventory_record.available_stock)
        inventory_record.available_stock -= claim_qty
        inventory_record.reserved_stock += claim_qty
        if po and po.sales_order_id:
            _claim_for_order(db, po.sales_order_id, item.material_id, claim_qty)

        recompute_inventory_status(inventory_record, db)

    if po and po.sales_order_id:
        sales_order = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == po.sales_order_id))
        if sales_order and sales_order.status == "Pending Supplier":
            process_sales_order_logic(po.sales_order_id, db)


def recompute_inventory_status(inventory_record: Inventory, db: Session) -> None:
    """Derives inventory_status from live available_stock vs. the material's
    reorder_level, since nothing else in the app ever recomputes this field —
    it was previously just a frozen value copied from the original seed CSV."""
    material = db.scalar(select(Material).where(Material.material_id == inventory_record.material_id))
    reorder_level = material.reorder_level if material else 10

    if inventory_record.available_stock <= reorder_level:
        inventory_record.inventory_status = "Critical Stock"
    elif inventory_record.available_stock <= reorder_level * 2:
        inventory_record.inventory_status = "Low Stock"
    else:
        inventory_record.inventory_status = "Normal"


def generate_id(prefix: str) -> str:
    """Helper function to create a random unique ID like 'PO-A1B2C3'"""
    random_text = uuid.uuid4().hex[:6].upper()
    return f"{prefix}-{random_text}"


def process_sales_order_logic(sales_order_id: str, db: Session):
    """
    Executes the main Business Process Flowchart logic for a given Sales Order.
    Handles 'Pending' (initial stock reservation) and 'Pending Supplier' (re-checking remaining shortages).
    """
    sales_order = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == sales_order_id))
    if sales_order is None:
        return {"status": "error", "message": "Sales order not found"}

    if sales_order.status not in ["Pending", "Pending Supplier"]:
        return {"status": "error", "message": f"Sales order is already in state '{sales_order.status}'"}

    bom_items = db.scalars(select(BOM).where(BOM.product_id == sales_order.product_id)).all()
    if not bom_items:
        return {"status": "error", "message": "No BOM found for this product. Cannot calculate requirements."}

    # If initial status is 'Pending', reserve available warehouse stock first
    if sales_order.status == "Pending":
        shortages_found = False
        for item in bom_items:
            total_quantity_needed = item.quantity_required * sales_order.order_quantity
            inventory_record = db.scalar(select(Inventory).where(Inventory.material_id == item.material_id))
            available_stock = inventory_record.available_stock if inventory_record else 0

            if available_stock >= total_quantity_needed:
                inventory_record.available_stock -= total_quantity_needed
                inventory_record.reserved_stock += total_quantity_needed
                inventory_record.current_stock = inventory_record.available_stock + inventory_record.reserved_stock
                _claim_for_order(db, sales_order_id, item.material_id, total_quantity_needed)
                recompute_inventory_status(inventory_record, db)
            else:
                if available_stock > 0:
                    inventory_record.reserved_stock += available_stock
                    inventory_record.available_stock = 0
                    inventory_record.current_stock = inventory_record.available_stock + inventory_record.reserved_stock
                    _claim_for_order(db, sales_order_id, item.material_id, available_stock)
                    recompute_inventory_status(inventory_record, db)
                shortages_found = True

        if not shortages_found:
            sales_order.status = "In Production"
            db.commit()
            return {
                "status": "success",
                "message": "Inventory was fully sufficient. Materials reserved and Sales Order moved to In Production.",
                "action": "allocated",
                "shortages": []
            }
        else:
            sales_order.status = "Pending Supplier"
            db.commit()

    # Calculate remaining unfulfilled shortages (total BOM needed - reserved stock - active issued POs)
    shortages = []
    for item in bom_items:
        total_quantity_needed = item.quantity_required * sales_order.order_quantity

        # Count quantity covered by still-in-flight POs. Accepted POs are
        # excluded — receive_purchase_order_stock() already folded their
        # quantity into this order's ledger claim (reserved_stock below),
        # so counting them here too would double-count the same units.
        existing_po_items = db.scalars(
            select(PurchaseOrderItem)
            .join(PurchaseOrder, PurchaseOrderItem.purchase_order_id == PurchaseOrder.purchase_order_id)
            .where(
                PurchaseOrder.sales_order_id == sales_order_id,
                PurchaseOrderItem.material_id == item.material_id,
                PurchaseOrder.status.not_in(["Rejected", "Accepted"])
            )
        ).all()
        po_covered_qty = sum(p.quantity for p in existing_po_items)

        # Count inventory already reserved for THIS order specifically (not
        # the material's shared Inventory.reserved_stock total, which mixes
        # in every other order that has ever claimed the same material).
        reserved_stock = _reserved_for_order(db, sales_order_id, item.material_id)

        # Remaining unfulfilled shortage
        remaining_shortage = total_quantity_needed - (reserved_stock + po_covered_qty)
        if remaining_shortage > 0:
            sm_rec = db.scalar(select(SupplierMaterial).where(SupplierMaterial.material_id == item.material_id))
            est_price = float(sm_rec.unit_price) if (sm_rec and sm_rec.unit_price) else 12.50
            est_total = round(remaining_shortage * est_price, 2)

            shortages.append({
                "material_id": item.material_id,
                "material_name": item.material_name,
                "shortage": int(remaining_shortage),
                "total_quantity_needed": int(total_quantity_needed),
                "reserved_stock": int(reserved_stock),
                "est_unit_price": est_price,
                "est_total_price": est_total
            })

    if not shortages:
        if sales_order.status != "In Production":
            sales_order.status = "In Production"
            db.commit()
        return {
            "status": "success",
            "message": f"All material requirements for Sales Order '{sales_order_id}' are fulfilled by warehouse stock & Purchase Orders.",
            "action": "allocated",
            "shortages": []
        }

    # Populate supplier recommendations for each remaining shortage
    for short in shortages:
        supplier_options = db.scalars(
            select(SupplierMaterial)
            .join(Supplier, SupplierMaterial.supplier_id == Supplier.supplier_id)
            .where(
                SupplierMaterial.material_id == short["material_id"],
                Supplier.status == "Active"
            )
            .order_by(SupplierMaterial.unit_price.asc())
        ).all()

        if not supplier_options:
            all_active = db.scalars(select(Supplier).where(Supplier.status == "Active")).all()
            options = []
            for s in all_active[:3]:
                options.append({
                    "supplier_id": s.supplier_id,
                    "supplier_name": s.supplier_name,
                    "unit_price": 18.50,
                    "lead_time": 4,
                    "maximum_capacity": 1000
                })
        else:
            options = []
            for opt in supplier_options:
                options.append({
                    "supplier_id": opt.supplier_id,
                    "supplier_name": opt.supplier_name,
                    "unit_price": float(opt.unit_price) if opt.unit_price else 0.0,
                    "lead_time": opt.lead_time,
                    "maximum_capacity": opt.maximum_capacity
                })

        short["available_suppliers"] = options

    return {
        "status": "success",
        "message": "Inventory insufficient. Admin must select suppliers for the missing materials.",
        "action": "awaiting_supplier_selection",
        "shortages": shortages,
    }


def backfill_order_reservations(db: Session) -> None:
    """
    One-time startup reconciliation for orders that were reserved against
    Inventory.reserved_stock *before* the per-order ledger (SalesOrderReservation)
    existed. Only orders still actively sourcing materials (Pending / Pending
    Supplier) are affected — anything that already reached In Production or
    beyond got everything it needed by definition and is left alone.

    For each such order with no ledger rows yet, claims from today's real
    available_stock exactly as a fresh process_sales_order_logic call would —
    this is a genuine (re)reservation against current stock, not a guess.
    Safe to run on every startup: an order is skipped once it has any ledger
    rows, so this never double-claims.
    """
    stuck_orders = db.scalars(
        select(SalesOrder).where(SalesOrder.status.in_(["Pending", "Pending Supplier"]))
    ).all()

    for so in stuck_orders:
        already_ledgered = db.scalar(
            select(SalesOrderReservation).where(SalesOrderReservation.sales_order_id == so.sales_order_id)
        )
        if already_ledgered:
            continue

        bom_items = db.scalars(select(BOM).where(BOM.product_id == so.product_id)).all()
        for item in bom_items:
            needed = item.quantity_required * so.order_quantity
            inventory_record = db.scalar(select(Inventory).where(Inventory.material_id == item.material_id))
            if not inventory_record or inventory_record.available_stock <= 0:
                continue

            claim = min(needed, inventory_record.available_stock)
            inventory_record.available_stock -= claim
            inventory_record.reserved_stock += claim
            inventory_record.current_stock = inventory_record.available_stock + inventory_record.reserved_stock
            _claim_for_order(db, so.sales_order_id, item.material_id, claim)
            recompute_inventory_status(inventory_record, db)

    db.commit()


def recommend_suppliers(material_id: str, required_qty: int, db: Session):
    """
    Ranks eligible suppliers for a given material requirement using multi-criteria scoring:
    Score = (0.4 * Price_Score) + (0.3 * LeadTime_Score) + (0.3 * Trust_Score)
    """
    suppliers_raw = db.scalars(
        select(SupplierMaterial)
        .join(Supplier, SupplierMaterial.supplier_id == Supplier.supplier_id)
        .where(
            SupplierMaterial.material_id == material_id,
            Supplier.status == "Active"
        )
    ).all()

    # Deduplicate supplier entries by supplier_id (keeping the primary entry per supplier)
    seen_sup_ids = set()
    unique_suppliers_raw = []
    for sm in suppliers_raw:
        if sm.supplier_id not in seen_sup_ids:
            seen_sup_ids.add(sm.supplier_id)
            unique_suppliers_raw.append(sm)
    suppliers_raw = unique_suppliers_raw

    if not suppliers_raw:
        # Fallback to active suppliers if unlinked
        all_active = db.scalars(select(Supplier).where(Supplier.status == "Active")).all()
        suppliers_raw = []
        for s in all_active:
            sm = SupplierMaterial(supplier_id=s.supplier_id, supplier_name=s.supplier_name, unit_price=18.50, lead_time=4, maximum_capacity=1000)
            suppliers_raw.append(sm)

    prices = [float(s.unit_price) for s in suppliers_raw if s.unit_price]
    lead_times = [s.lead_time for s in suppliers_raw if s.lead_time]

    min_price = min(prices) if prices else 1.0
    min_lead = min(lead_times) if lead_times else 1

    scored_suppliers = []
    for sm in suppliers_raw:
        sup = db.scalar(select(Supplier).where(Supplier.supplier_id == sm.supplier_id))
        trust_score = sup.trust_score if (sup and sup.trust_score is not None) else 100.0

        unit_price = float(sm.unit_price) if sm.unit_price else 1.0
        lead_time = sm.lead_time if sm.lead_time else 1

        price_score = min_price / unit_price if unit_price > 0 else 1.0
        lead_score = min_lead / lead_time if lead_time > 0 else 1.0
        trust_norm = trust_score / 100.0

        final_score = round((0.4 * price_score) + (0.3 * lead_score) + (0.3 * trust_norm), 3)

        # Calculate capacity already allocated to active (non-rejected) POs
        existing_poi_items = db.scalars(
            select(PurchaseOrderItem)
            .join(PurchaseOrder, PurchaseOrderItem.purchase_order_id == PurchaseOrder.purchase_order_id)
            .where(
                PurchaseOrder.supplier_id == sm.supplier_id,
                PurchaseOrderItem.material_id == material_id,
                PurchaseOrder.status != "Rejected"
            )
        ).all()
        used_cap = sum(p.quantity for p in existing_poi_items)
        max_cap = sm.maximum_capacity if sm.maximum_capacity is not None else 1000
        rem_cap = max(0, max_cap - used_cap)

        scored_suppliers.append({
            "supplier_id": sm.supplier_id,
            "supplier_name": sm.supplier_name,
            "unit_price": unit_price,
            "lead_time": lead_time,
            "maximum_capacity": rem_cap,
            "total_capacity": max_cap,
            "used_capacity": used_cap,
            "trust_score": trust_score,
            "score": final_score
        })

    scored_suppliers.sort(key=lambda x: x["score"], reverse=True)

    for idx, s in enumerate(scored_suppliers, 1):
        s["rank"] = idx

    return scored_suppliers
