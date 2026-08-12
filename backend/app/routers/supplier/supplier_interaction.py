# ==============================================================================
# MRIP - Supplier Interaction Router
# Purpose: Exposes HTTP REST endpoints for Supplier PO review, negotiation,
#          counter-proposals, rejections, and Admin approvals.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import get_db
from app.models import PurchaseOrder, User
from app.services.auth import get_admin_user, get_supplier_user
from app.schemas.data import CounterProposalRequest, PORejectionRequest
from app.services.supplier import (
    supplier_accept_po,
    supplier_counter_proposal,
    supplier_reject_po,
    admin_accept_counter_proposal,
    admin_reject_counter_proposal,
    admin_counter_proposal
)
from app.services.audit import log_audit_event

router = APIRouter()


def _po_context(db: Session, po_id: str):
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == po_id))
    if not po:
        return po_id, "an unknown supplier"
    return po.sales_order_id, po.supplier_name


def _require_own_po(db: Session, po_id: str, current_user: User) -> None:
    """A supplier account may only act on Purchase Orders addressed to them."""
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == po_id))
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order not found.")
    if po.supplier_id != current_user.supplier_id:
        raise HTTPException(status_code=403, detail="This Purchase Order does not belong to your supplier account.")


@router.post("/orders/{po_id}/accept")
def accept_purchase_order(po_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_supplier_user)):
    _require_own_po(db, po_id, current_user)
    try:
        result = supplier_accept_po(db, po_id)
        so_id, supplier_name = _po_context(db, po_id)
        log_audit_event(
            db, category="Purchase Orders", action="PO Accepted by Supplier",
            performed_by=f"supplier ({supplier_name})",
            details=f"Supplier accepted Purchase Order {po_id} for {so_id}.", severity="Success"
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/orders/{po_id}/counter-proposal")
def submit_counter_proposal(
    po_id: str,
    payload: CounterProposalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_supplier_user)
):
    _require_own_po(db, po_id, current_user)
    try:
        result = supplier_counter_proposal(
            db=db,
            purchase_order_id=po_id,
            proposed_quantity=payload.proposed_quantity,
            proposed_delivery_date=payload.proposed_delivery_date,
            proposed_unit_price=payload.proposed_unit_price,
            notes=payload.notes
        )
        so_id, supplier_name = _po_context(db, po_id)
        log_audit_event(
            db, category="Purchase Orders", action="PO Counter-Proposal Submitted by Supplier",
            performed_by=f"supplier ({supplier_name})",
            details=f"Supplier submitted a counter-proposal for {po_id} ({so_id}).",
            severity="Warning"
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/orders/{po_id}/reject")
def reject_purchase_order(
    po_id: str,
    payload: PORejectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_supplier_user)
):
    _require_own_po(db, po_id, current_user)
    try:
        result = supplier_reject_po(db, po_id, payload.reason or "Supplier unable to fulfill")
        so_id, supplier_name = _po_context(db, po_id)
        log_audit_event(
            db, category="Purchase Orders", action="PO Rejected by Supplier",
            performed_by=f"supplier ({supplier_name})",
            details=f"Supplier rejected Purchase Order {po_id} for {so_id}.", severity="Danger"
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/orders/{po_id}/admin-accept-counter")
def admin_accept_counter(po_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_admin_user)):
    try:
        result = admin_accept_counter_proposal(db, po_id)
        so_id, supplier_name = _po_context(db, po_id)
        log_audit_event(
            db, category="Purchase Orders", action="Admin Accepted Counter-Proposal",
            performed_by=f"admin ({current_user.username})",
            details=f"Accepted counter-proposal for {po_id} ({supplier_name}, {so_id}).", severity="Success"
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/orders/{po_id}/admin-reject-counter")
def admin_reject_counter(po_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_admin_user)):
    try:
        result = admin_reject_counter_proposal(db, po_id)
        so_id, supplier_name = _po_context(db, po_id)
        log_audit_event(
            db, category="Purchase Orders", action="Admin Rejected Counter-Proposal",
            performed_by=f"admin ({current_user.username})",
            details=f"Rejected counter-proposal for {po_id} ({supplier_name}, {so_id}).", severity="Danger"
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/orders/{po_id}/admin-counter")
def admin_counter(
    po_id: str,
    payload: CounterProposalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    try:
        result = admin_counter_proposal(
            db=db,
            purchase_order_id=po_id,
            proposed_quantity=payload.proposed_quantity,
            proposed_delivery_date=payload.proposed_delivery_date,
            proposed_unit_price=payload.proposed_unit_price,
            notes=payload.notes
        )
        so_id, supplier_name = _po_context(db, po_id)
        log_audit_event(
            db, category="Purchase Orders", action="Admin Countered Supplier Proposal",
            performed_by=f"admin ({current_user.username})",
            details=f"Submitted revised terms for {po_id} ({supplier_name}, {so_id}). Awaiting supplier response.",
            severity="Info"
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
