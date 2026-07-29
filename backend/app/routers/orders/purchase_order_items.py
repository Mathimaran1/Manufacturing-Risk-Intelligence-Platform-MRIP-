# ==============================================================================
# MRIP - Purchase Order Items Router
# Purpose: HTTP requests for specific items inside a Purchase Order.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional

from app.database import get_db
from app.models import PurchaseOrderItem
from app.schemas.data import PurchaseOrderItemCreate, PurchaseOrderItemUpdate, PurchaseOrderItemResponse, PurchaseOrderItemFilter
from app.services.auth import get_current_user

router = APIRouter()


@router.post("/search", response_model=list[PurchaseOrderItemResponse])
def search_purchase_order_items(
    filters: PurchaseOrderItemFilter,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(PurchaseOrderItem)

    if filters.purchaseOrderId:
        stmt = stmt.where(PurchaseOrderItem.purchase_order_id == filters.purchaseOrderId)
    if filters.materialId:
        stmt = stmt.where(PurchaseOrderItem.material_id == filters.materialId)
    if filters.productId:
        stmt = stmt.where(PurchaseOrderItem.product_id == filters.productId)

    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{purchaseOrderItemId}", response_model=PurchaseOrderItemResponse)
def get_purchase_order_item(purchaseOrderItemId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    poi = db.scalar(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_item_id == purchaseOrderItemId))
    if not poi:
        raise HTTPException(status_code=404, detail="Purchase order item not found")
    return poi


@router.post("/", response_model=PurchaseOrderItemResponse, status_code=201)
def create_purchase_order_item(payload: PurchaseOrderItemCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.scalar(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_item_id == payload.purchase_order_item_id)):
        raise HTTPException(status_code=400, detail="Purchase order item ID already exists")
        
    poi = PurchaseOrderItem(**payload.model_dump())
    db.add(poi)
    db.commit()
    db.refresh(poi)
    return poi


@router.put("/{purchaseOrderItemId}", response_model=PurchaseOrderItemResponse)
def update_purchase_order_item(purchaseOrderItemId: str, payload: PurchaseOrderItemUpdate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    poi = db.scalar(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_item_id == purchaseOrderItemId))
    if not poi:
        raise HTTPException(status_code=404, detail="Purchase order item not found")
        
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(poi, field, value)
        
    db.commit()
    db.refresh(poi)
    return poi


@router.delete("/{purchaseOrderItemId}", status_code=204)
def delete_purchase_order_item(purchaseOrderItemId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    poi = db.scalar(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_item_id == purchaseOrderItemId))
    if not poi:
        raise HTTPException(status_code=404, detail="Purchase order item not found")
        
    db.delete(poi)
    db.commit()
    return None
