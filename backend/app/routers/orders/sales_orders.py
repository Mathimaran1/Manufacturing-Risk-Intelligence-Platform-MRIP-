# ==============================================================================
# MRIP - Sales Orders Router
# Purpose: HTTP requests related to Sales Orders (Customer Orders).
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional
from datetime import date

from app.database import get_db
from app.models import SalesOrder
from app.schemas.data import SalesOrderCreate, SalesOrderUpdate, SalesOrderResponse, SalesOrderFilter
from app.services.business.business_process import process_sales_order_logic
from app.services.audit import log_audit_event

router = APIRouter()


@router.get("/", response_model=list[SalesOrderResponse])
def get_all_sales_orders(db: Session = Depends(get_db)):
    """Fetch all Sales Orders directly from PostgreSQL Database in Descending Order (Newest First)."""
    return db.scalars(select(SalesOrder).order_by(SalesOrder.sales_order_id.desc())).all()


@router.post("/search", response_model=list[SalesOrderResponse])
def search_sales_orders(
    filters: SalesOrderFilter,
    db: Session = Depends(get_db),
):
    stmt = select(SalesOrder)

    if filters.customerName:
        stmt = stmt.where(SalesOrder.customer_name.ilike(f"%{filters.customerName}%"))
    if filters.customerEmail:
        stmt = stmt.where(SalesOrder.customer_email.ilike(f"%{filters.customerEmail}%"))
    if filters.productId:
        stmt = stmt.where(SalesOrder.product_id == filters.productId)
    if filters.status:
        stmt = stmt.where(SalesOrder.status == filters.status)
        
    if filters.fromDate:
        stmt = stmt.where(SalesOrder.order_date >= filters.fromDate)
    if filters.toDate:
        stmt = stmt.where(SalesOrder.order_date <= filters.toDate)

    sort_column = getattr(SalesOrder, filters.sort, None) if filters.sort else SalesOrder.sales_order_id
    if sort_column is not None:
        if filters.order == "asc":
            stmt = stmt.order_by(sort_column.asc())
        else:
            stmt = stmt.order_by(sort_column.desc())
    else:
        stmt = stmt.order_by(SalesOrder.sales_order_id.desc())

    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{salesOrderId}", response_model=SalesOrderResponse)
def get_sales_order(salesOrderId: str, db: Session = Depends(get_db)):
    so = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == salesOrderId))
    if not so:
        raise HTTPException(status_code=404, detail="Sales order not found")
    return so


@router.post("/", response_model=SalesOrderResponse, status_code=201)
def create_sales_order(payload: SalesOrderCreate, db: Session = Depends(get_db)):
    if db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == payload.sales_order_id)):
        raise HTTPException(status_code=400, detail="Sales order ID already exists")
        
    so = SalesOrder(**payload.model_dump())
    db.add(so)
    db.commit()
    db.refresh(so)

    # Reserve available warehouse stock against this order's BOM requirements
    # immediately, so Inventory reflects the new order right away instead of
    # staying frozen until someone manually evaluates it. A failure here must
    # not undo the order itself — it was already committed successfully.
    try:
        process_sales_order_logic(so.sales_order_id, db)
        db.refresh(so)
    except Exception:
        db.rollback()

    log_audit_event(
        db, category="Sales Orders", action="Sales Order Created",
        performed_by=f"customer intake ({so.customer_name})",
        details=f"Created {so.sales_order_id} for {so.product_name} x{so.order_quantity} units. Status: {so.status}.",
        severity="Info"
    )
    db.commit()

    return so


@router.post("/{salesOrderId}/recheck-shortages")
def recheck_shortages(salesOrderId: str, db: Session = Depends(get_db)):
    """
    Re-runs shortage detection for an order still gathering materials
    (Pending / Pending Supplier). The shortage list a user acts on to issue
    POs is otherwise only ever computed once, at creation time — if a
    material's shortage went undetected then (e.g. due to a since-fixed
    scoring bug, or new POs/inventory changes since), there was previously
    no way to re-surface it without recreating the order. Returns the same
    shape as creation's shortage response, including current supplier
    options for anything still outstanding.
    """
    so = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == salesOrderId))
    if not so:
        raise HTTPException(status_code=404, detail="Sales order not found")
    return process_sales_order_logic(salesOrderId, db)
