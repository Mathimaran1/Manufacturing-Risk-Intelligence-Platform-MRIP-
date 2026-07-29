# ==============================================================================
# MRIP - Purchase Orders Router
# Purpose: HTTP requests for Purchase Orders.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional
from datetime import date

from app.database import get_db
from app.models import PurchaseOrder
from app.schemas.data import PurchaseOrderCreate, PurchaseOrderUpdate, PurchaseOrderResponse, PurchaseOrderFilter
from app.services.auth import get_current_user

router = APIRouter()


@router.post("/search", response_model=list[PurchaseOrderResponse])
def search_purchase_orders(
    filters: PurchaseOrderFilter,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    from app.models import RiskAssessment

    stmt = select(PurchaseOrder)

    if filters.supplierId:
        stmt = stmt.where(PurchaseOrder.supplier_id == filters.supplierId)
    if filters.salesOrderId:
        stmt = stmt.where(PurchaseOrder.sales_order_id == filters.salesOrderId)
    if filters.status:
        stmt = stmt.where(PurchaseOrder.status == filters.status)
    if filters.fromDate:
        stmt = stmt.where(PurchaseOrder.order_date >= filters.fromDate)
    if filters.toDate:
        stmt = stmt.where(PurchaseOrder.order_date <= filters.toDate)
        
    if filters.riskLevel:
        risky_po_stmt = select(RiskAssessment.purchase_order_id).where(RiskAssessment.risk_level == filters.riskLevel)
        stmt = stmt.where(PurchaseOrder.purchase_order_id.in_(risky_po_stmt))

    stmt = stmt.order_by(PurchaseOrder.order_date.desc())
    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{purchaseOrderId}", response_model=PurchaseOrderResponse)
def get_purchase_order(purchaseOrderId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchaseOrderId))
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return po


@router.post("/", response_model=PurchaseOrderResponse, status_code=201)
def create_purchase_order(payload: PurchaseOrderCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == payload.purchase_order_id)):
        raise HTTPException(status_code=400, detail="Purchase order ID already exists")
        
    po = PurchaseOrder(**payload.model_dump())
    db.add(po)
    db.commit()
    db.refresh(po)
    return po


@router.put("/{purchaseOrderId}", response_model=PurchaseOrderResponse)
def update_purchase_order(purchaseOrderId: str, payload: PurchaseOrderUpdate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchaseOrderId))
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
        
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(po, field, value)
        
    db.commit()
    db.refresh(po)
    return po


@router.delete("/{purchaseOrderId}", status_code=204)
def delete_purchase_order(purchaseOrderId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.purchase_order_id == purchaseOrderId))
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
        
    db.delete(po)
    db.commit()
    return None
