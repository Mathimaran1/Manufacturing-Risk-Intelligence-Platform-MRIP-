# ==============================================================================
# MRIP - Inventory Router
# Purpose: HTTP requests related to Inventory tracking.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional
from pydantic import BaseModel

from app.database import get_db
from app.models import Inventory
from app.schemas.data import InventoryCreate, InventoryUpdate, InventoryResponse, InventoryFilter
from app.services.auth import get_current_user

router = APIRouter()


@router.post("/search", response_model=list[InventoryResponse])
def search_inventory(
    filters: InventoryFilter,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(Inventory)

    if filters.materialId:
        stmt = stmt.where(Inventory.material_id == filters.materialId)
    if filters.status:
        stmt = stmt.where(Inventory.inventory_status == filters.status)
    if filters.lowStock:
        stmt = stmt.where(Inventory.inventory_status == "Low Stock")
    if filters.critical:
        stmt = stmt.where(Inventory.inventory_status == "Critical Stock")
    if filters.availableLessThan is not None:
        stmt = stmt.where(Inventory.available_stock < filters.availableLessThan)

    sort_column = getattr(Inventory, filters.sort, None) if filters.sort else Inventory.inventory_id
    if sort_column is not None:
        if filters.order == "desc":
            stmt = stmt.order_by(sort_column.desc())
        else:
            stmt = stmt.order_by(sort_column.asc())

    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{inventoryId}", response_model=InventoryResponse)
def get_inventory(inventoryId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    inv = db.scalar(select(Inventory).where(Inventory.inventory_id == inventoryId))
    if not inv:
        raise HTTPException(status_code=404, detail="Inventory record not found")
    return inv


@router.post("/", response_model=InventoryResponse, status_code=201)
def create_inventory(payload: InventoryCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.scalar(select(Inventory).where(Inventory.inventory_id == payload.inventory_id)):
        raise HTTPException(status_code=400, detail="Inventory ID already exists")
        
    inv = Inventory(**payload.model_dump())
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return inv


@router.put("/{inventoryId}", response_model=InventoryResponse)
def update_inventory(inventoryId: str, payload: InventoryUpdate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    inv = db.scalar(select(Inventory).where(Inventory.inventory_id == inventoryId))
    if not inv:
        raise HTTPException(status_code=404, detail="Inventory record not found")
        
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(inv, field, value)
        
    db.commit()
    db.refresh(inv)
    return inv


@router.delete("/{inventoryId}", status_code=204)
def delete_inventory(inventoryId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    inv = db.scalar(select(Inventory).where(Inventory.inventory_id == inventoryId))
    if not inv:
        raise HTTPException(status_code=404, detail="Inventory record not found")
        
    db.delete(inv)
    db.commit()
    return None


class CheckInventoryRequest(BaseModel):
    product_id: str
    quantity: int

@router.post("/check")
def check_inventory(payload: CheckInventoryRequest, db: Session = Depends(get_db), _=Depends(get_current_user)):
    from app.models import BOM

    bom_items = db.scalars(select(BOM).where(BOM.product_id == payload.product_id)).all()
    if not bom_items:
        raise HTTPException(status_code=404, detail="No BOM found for this product")

    results = []
    for item in bom_items:
        inv = db.scalar(select(Inventory).where(Inventory.material_id == item.material_id))
        required = item.quantity_required * payload.quantity
        available = inv.available_stock if inv else 0
        
        results.append({
            "material_id": item.material_id,
            "material_name": item.material_name,
            "required": required,
            "available": available,
            "sufficient": available >= required,
            "shortage": max(0, required - available),
        })

    return {
        "product_id": payload.product_id,
        "order_quantity": payload.quantity,
        "all_sufficient": all(r["sufficient"] for r in results),
        "materials": results,
    }
