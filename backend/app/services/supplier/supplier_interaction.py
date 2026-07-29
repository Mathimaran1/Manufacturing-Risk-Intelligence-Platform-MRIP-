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
from app.services.business.business_process import recommend_suppliers



def _adjust_trust_score(supplier: Supplier, points: float):
    """Safely adjusts supplier trust score between 0.0 and 100.0."""
    new_score = supplier.trust_score + points
    supplier.trust_score = max(0.0, min(100.0, round(new_score, 2)))


def supplier_accept_po(db: Session, purchase_order_id: str) -> Dict[str, Any]:
    """
    Supplier accepts the Purchase Order as-is.
    Status -> 'Accepted'. Trust score increases slightly (+1).
    """
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchase_order_id))
    if not po:
        raise ValueError("Purchase Order not found.")

    po.status = "Accepted"

    supplier = db.scalar(select(Supplier).where(Supplier.supplier_id == po.supplier_id))
    if supplier:
        supplier.total_orders += 1
        supplier.completed_orders += 1
        _adjust_trust_score(supplier, +1.0)

    db.commit()
    db.refresh(po)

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
        _adjust_trust_score(supplier, -2.0)

    db.commit()
    db.refresh(po)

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
        supplier.rejected_orders += 1
        _adjust_trust_score(supplier, -10.0)

    po_item = db.scalar(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == purchase_order_id))
    material_id = po_item.material_id if po_item else None
    required_qty = po_item.quantity if po_item else 1

    alternative_suppliers = []
    if material_id:
        alternative_suppliers = recommend_suppliers(material_id, required_qty, db)
        alternative_suppliers = [s for s in alternative_suppliers if s["supplier_id"] != po.supplier_id]

    db.commit()
    db.refresh(po)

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
    if not po or po.status != "Counter Proposed":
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
    db.commit()
    db.refresh(po)

    return {
        "message": f"Admin accepted counter proposal for PO {purchase_order_id}.",
        "status": po.status,
        "final_delivery_date": po.expected_delivery_date,
        "balance_shortage_recommendations": balance_recommendations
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

    return {
        "message": f"Admin rejected counter proposal. Recommended alternative suppliers.",
        "status": po.status,
        "recommended_alternative_suppliers": alternative_suppliers
    }
