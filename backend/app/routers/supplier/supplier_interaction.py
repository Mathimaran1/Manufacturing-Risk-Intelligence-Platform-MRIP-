# ==============================================================================
# MRIP - Supplier Interaction Router
# Purpose: Exposes HTTP REST endpoints for Supplier PO review, negotiation,
#          counter-proposals, rejections, and Admin approvals.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.auth import get_current_user
from app.schemas.data import CounterProposalRequest, PORejectionRequest
from app.services.supplier import (
    supplier_accept_po,
    supplier_counter_proposal,
    supplier_reject_po,
    admin_accept_counter_proposal,
    admin_reject_counter_proposal
)

router = APIRouter()


@router.post("/orders/{po_id}/accept")
def accept_purchase_order(po_id: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    try:
        return supplier_accept_po(db, po_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/orders/{po_id}/counter-proposal")
def submit_counter_proposal(
    po_id: str, 
    payload: CounterProposalRequest, 
    db: Session = Depends(get_db), 
    _=Depends(get_current_user)
):
    try:
        return supplier_counter_proposal(
            db=db,
            purchase_order_id=po_id,
            proposed_quantity=payload.proposed_quantity,
            proposed_delivery_date=payload.proposed_delivery_date,
            proposed_unit_price=payload.proposed_unit_price,
            notes=payload.notes
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/orders/{po_id}/reject")
def reject_purchase_order(
    po_id: str, 
    payload: PORejectionRequest, 
    db: Session = Depends(get_db), 
    _=Depends(get_current_user)
):
    try:
        return supplier_reject_po(db, po_id, payload.reason or "Supplier unable to fulfill")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/orders/{po_id}/admin-accept-counter")
def admin_accept_counter(po_id: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    try:
        return admin_accept_counter_proposal(db, po_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/orders/{po_id}/admin-reject-counter")
def admin_reject_counter(po_id: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    try:
        return admin_reject_counter_proposal(db, po_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
