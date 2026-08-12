# ==============================================================================
# MRIP - Supplier Interaction & Trust Score Service Module
# Purpose: Handles PO negotiation (Accept, Counter-Proposal, Reject) and
#          dynamically updates Supplier Trust Scores & Re-recommendations
#          with safe text truncation for database VARCHAR(500) hygiene.
# ==============================================================================

from sqlalchemy.orm import Session
from sqlalchemy import select
from datetime import date
from typing import Optional, Dict, Any

from app.models import PurchaseOrder, PurchaseOrderItem, Supplier
from app.services.business.business_process import recommend_suppliers, receive_purchase_order_stock
from app.services.risk.risk_engine import evaluate_order_risk


def _refresh_risk_for_po(db: Session, po: PurchaseOrder) -> None:
    """
    Every action here (accept/counter/reject, by either side) changes facts
    the risk engine scores on — outstanding counter-proposals, delivery
    dates, supplier reliability — so Revenue at Risk and the risk level on
    the linked Sales Order would otherwise go stale the moment a PO is
    resolved. Re-run it inline instead of leaving it to a manual re-evaluate.
    Best-effort: a risk-engine hiccup (e.g. the LLM call) must never roll
    back or block the PO action that already succeeded.
    """
    if not po.sales_order_id:
        return
    try:
        evaluate_order_risk(po.sales_order_id, db)
    except Exception as e:
        print(f"Risk re-evaluation skipped for {po.sales_order_id}: {e}")


def compute_supplier_trust_score(supplier: Supplier) -> float:
    """
    Industrial Supplier Performance Scorecard (adapted from the same weighted
    formula used for per-order supply risk in supply_risk_engine.py):
      - Promise-Keeping / OTD proxy (40%): 100 x (1 - counter-proposal rate).
        A supplier who has to counter-propose is, by definition, not
        delivering on the originally agreed terms.
      - Quality (35%): 100 x (1 - rejection rate).
      - Reliability (15%): 100 x completed / total orders.
      - Compliance (10%): 100 if Active, 0 if Suspended.
    Rate-based and naturally bounded to [0, 100] — unlike a cumulative
    +1/-2/-10 counter, it can't ceiling at 100 just from having a large
    volume of successful orders.
    """
    total = supplier.total_orders or 0
    if total <= 0:
        return 100.0

    completed = supplier.completed_orders or 0
    countered = supplier.counter_proposals or 0
    rejected = supplier.rejected_orders or 0

    counter_rate = countered / total
    rejection_rate = rejected / total

    promise_keeping = max(0.0, 100.0 * (1 - counter_rate))
    quality = max(0.0, 100.0 * (1 - rejection_rate))
    reliability = 100.0 * completed / total
    compliance = 100.0 if str(supplier.status).lower() == "active" else 0.0

    score = (0.40 * promise_keeping) + (0.35 * quality) + (0.15 * reliability) + (0.10 * compliance)
    return round(max(0.0, min(100.0, score)), 2)


# The real data uses "Counter Proposal" throughout (all 75 rows); "Counter
# Proposed" was the originally-assumed value but never actually appears.
# Accept both so admin actions work regardless of which one a given PO has.
COUNTER_PROPOSAL_STATUSES = ("Counter Proposal", "Counter Proposed")


def supplier_accept_po(db: Session, purchase_order_id: str) -> Dict[str, Any]:
    """
    Supplier accepts the Purchase Order as-is.
    Status -> 'Accepted'. Trust score increases slightly (+1).
    """
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchase_order_id))
    if not po:
        raise ValueError("Purchase Order not found.")

    po.status = "Accepted"
    receive_purchase_order_stock(db, purchase_order_id)

    supplier = db.scalar(select(Supplier).where(Supplier.supplier_id == po.supplier_id))
    if supplier:
        supplier.total_orders += 1
        supplier.completed_orders += 1
        supplier.trust_score = compute_supplier_trust_score(supplier)

    db.commit()
    db.refresh(po)
    _refresh_risk_for_po(db, po)

    return {
        "message": f"Purchase Order {purchase_order_id} accepted successfully.",
        "status": po.status,
        "new_trust_score": supplier.trust_score if supplier else None
    }


def supplier_counter_proposal(
    db: Session,
    purchase_order_id: str,
    proposed_quantity: Optional[int] = None,
    proposed_delivery_date: Optional[date] = None,
    proposed_unit_price: Optional[float] = None,
    notes: Optional[str] = None
) -> Dict[str, Any]:
    """
    Supplier submits a Counter Proposal (new date, price, or partial quantity).
    Status -> 'Counter Proposed'. Small trust penalty (-2 points).
    """
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchase_order_id))
    if not po:
        raise ValueError("Purchase Order not found.")

    po.status = "Counter Proposed"
    if proposed_quantity is not None:
        po.proposed_quantity = proposed_quantity
    if proposed_delivery_date is not None:
        po.proposed_delivery_date = proposed_delivery_date
    if proposed_unit_price is not None:
        po.proposed_unit_price = proposed_unit_price
    if notes:
        po.counter_proposal_notes = notes[:480]

    supplier = db.scalar(select(Supplier).where(Supplier.supplier_id == po.supplier_id))
    if supplier:
        supplier.counter_proposals += 1
        supplier.trust_score = compute_supplier_trust_score(supplier)

    db.commit()
    db.refresh(po)
    _refresh_risk_for_po(db, po)

    return {
        "message": f"Counter proposal submitted for PO {purchase_order_id}.",
        "status": po.status,
        "proposed_quantity": po.proposed_quantity,
        "proposed_delivery_date": po.proposed_delivery_date,
        "proposed_unit_price": po.proposed_unit_price,
        "new_trust_score": supplier.trust_score if supplier else None
    }


def supplier_reject_po(db: Session, purchase_order_id: str, reason: str = "Supplier unable to fulfill") -> Dict[str, Any]:
    """
    Supplier rejects the Purchase Order.
    Status -> 'Rejected'. Major trust penalty (-10 points).
    Triggers re-recommendation of alternative suppliers.
    """
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchase_order_id))
    if not po:
        raise ValueError("Purchase Order not found.")

    po.status = "Rejected"
    po.rejection_reason = reason[:480]

    supplier = db.scalar(select(Supplier).where(Supplier.supplier_id == po.supplier_id))
    if supplier:
        supplier.total_orders += 1
        supplier.rejected_orders += 1
        supplier.trust_score = compute_supplier_trust_score(supplier)

    po_item = db.scalar(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == purchase_order_id))
    material_id = po_item.material_id if po_item else None
    required_qty = po_item.quantity if po_item else 1

    alternative_suppliers = []
    if material_id:
        alternative_suppliers = recommend_suppliers(material_id, required_qty, db)
        alternative_suppliers = [s for s in alternative_suppliers if s["supplier_id"] != po.supplier_id]

    db.commit()
    db.refresh(po)
    _refresh_risk_for_po(db, po)

    return {
        "message": f"PO {purchase_order_id} rejected by supplier. Alternative suppliers recommended.",
        "status": po.status,
        "rejection_reason": po.rejection_reason,
        "new_trust_score": supplier.trust_score if supplier else None,
        "recommended_alternative_suppliers": alternative_suppliers
    }


def admin_accept_counter_proposal(db: Session, purchase_order_id: str) -> Dict[str, Any]:
    """
    Admin accepts the supplier's counter proposal.
    If partial quantity was proposed, triggers recommendation for remaining balance.
    """
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchase_order_id))
    if not po or po.status not in COUNTER_PROPOSAL_STATUSES:
        raise ValueError("PO is not in 'Counter Proposed' status.")

    po_item = db.scalar(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == purchase_order_id))
    balance_recommendations = []
    
    if po.proposed_quantity is not None and po_item:
        original_qty = po_item.quantity
        if po.proposed_quantity < original_qty:
            shortage_balance = original_qty - po.proposed_quantity
            po_item.quantity = po.proposed_quantity
            po_item.total_price = po_item.quantity * po_item.unit_price

            balance_recommendations = recommend_suppliers(po_item.material_id, shortage_balance, db)
            balance_recommendations = [s for s in balance_recommendations if s["supplier_id"] != po.supplier_id]

    if po.proposed_delivery_date:
        po.expected_delivery_date = po.proposed_delivery_date
    if po.proposed_unit_price is not None and po_item:
        po_item.unit_price = po.proposed_unit_price
        po_item.total_price = po_item.quantity * po.proposed_unit_price

    po.status = "Accepted"
    receive_purchase_order_stock(db, purchase_order_id)
    db.commit()
    db.refresh(po)
    _refresh_risk_for_po(db, po)

    return {
        "message": f"Admin accepted counter proposal for PO {purchase_order_id}.",
        "status": po.status,
        "final_delivery_date": po.expected_delivery_date,
        "balance_shortage_recommendations": balance_recommendations
    }


def admin_counter_proposal(
    db: Session,
    purchase_order_id: str,
    proposed_quantity: Optional[int] = None,
    proposed_delivery_date: Optional[date] = None,
    proposed_unit_price: Optional[float] = None,
    notes: Optional[str] = None
) -> Dict[str, Any]:
    """
    Admin pushes back with revised terms instead of accepting/rejecting the
    supplier's counter-proposal outright. Overwrites the shared proposed_*
    fields with the admin's own ask and stays in 'Counter Proposed' so it
    re-enters the supplier's action queue. The note is tagged with an
    [Admin Counter] marker so the UI can tell whose turn it is to act next —
    the schema has one shared set of proposed_* fields, not a full
    back-and-forth negotiation thread.
    """
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchase_order_id))
    if not po or po.status not in COUNTER_PROPOSAL_STATUSES:
        raise ValueError("PO is not in 'Counter Proposed' status.")

    if proposed_quantity is not None:
        po.proposed_quantity = proposed_quantity
    if proposed_delivery_date is not None:
        po.proposed_delivery_date = proposed_delivery_date
    if proposed_unit_price is not None:
        po.proposed_unit_price = proposed_unit_price

    note_text = (notes or "Admin proposed revised terms.")[:460]
    po.counter_proposal_notes = f"[Admin Counter] {note_text}"

    db.commit()
    db.refresh(po)
    _refresh_risk_for_po(db, po)

    return {
        "message": f"Admin countered PO {purchase_order_id} — awaiting supplier response.",
        "status": po.status,
        "proposed_quantity": po.proposed_quantity,
        "proposed_delivery_date": po.proposed_delivery_date,
        "proposed_unit_price": po.proposed_unit_price
    }


def admin_reject_counter_proposal(db: Session, purchase_order_id: str) -> Dict[str, Any]:
    """
    Admin rejects the supplier's counter proposal.
    Re-runs supplier recommendation to select a different supplier.
    """
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchase_order_id))
    if not po:
        raise ValueError("Purchase Order not found.")

    po.status = "Rejected"
    
    po_item = db.scalar(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == purchase_order_id))
    material_id = po_item.material_id if po_item else None
    required_qty = po_item.quantity if po_item else 1

    alternative_suppliers = []
    if material_id:
        alternative_suppliers = recommend_suppliers(material_id, required_qty, db)
        alternative_suppliers = [s for s in alternative_suppliers if s["supplier_id"] != po.supplier_id]

    db.commit()
    _refresh_risk_for_po(db, po)

    return {
        "message": f"Admin rejected counter proposal. Recommended alternative suppliers.",
        "status": po.status,
        "recommended_alternative_suppliers": alternative_suppliers
    }
