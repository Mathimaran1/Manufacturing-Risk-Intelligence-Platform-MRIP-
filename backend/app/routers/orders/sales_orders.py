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
from app.services.auth import get_current_user

router = APIRouter()


@router.post("/search", response_model=list[SalesOrderResponse])
def search_sales_orders(
    filters: SalesOrderFilter,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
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

    sort_column = getattr(SalesOrder, filters.sort, None) if filters.sort else SalesOrder.order_date
    if sort_column is not None:
        if filters.order == "desc":
            stmt = stmt.order_by(sort_column.desc())
        else:
            stmt = stmt.order_by(sort_column.asc())

    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{salesOrderId}", response_model=SalesOrderResponse)
def get_sales_order(salesOrderId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    so = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == salesOrderId))
    if not so:
        raise HTTPException(status_code=404, detail="Sales order not found")
    return so


@router.post("/", response_model=SalesOrderResponse, status_code=201)
def create_sales_order(payload: SalesOrderCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == payload.sales_order_id)):
        raise HTTPException(status_code=400, detail="Sales order ID already exists")
        
    so = SalesOrder(**payload.model_dump())
    db.add(so)
    db.commit()
    db.refresh(so)
    return so


@router.put("/{salesOrderId}", response_model=SalesOrderResponse)
def update_sales_order(salesOrderId: str, payload: SalesOrderUpdate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    so = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == salesOrderId))
    if not so:
        raise HTTPException(status_code=404, detail="Sales order not found")
        
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(so, field, value)
        
    db.commit()
    db.refresh(so)
    return so


@router.delete("/{salesOrderId}", status_code=204)
def delete_sales_order(salesOrderId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    so = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == salesOrderId))
    if not so:
        raise HTTPException(status_code=404, detail="Sales order not found")
        
    db.delete(so)
    db.commit()
    return None


@router.post("/{sales_order_id}/process")
def process_sales_order(sales_order_id: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    from app.services.business.business_process import process_sales_order_logic
    
    result = process_sales_order_logic(sales_order_id, db)
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result["message"])
        
    return result
