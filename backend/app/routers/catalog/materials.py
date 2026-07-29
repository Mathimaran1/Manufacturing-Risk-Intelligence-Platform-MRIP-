# ==============================================================================
# MRIP - Materials Router
# Purpose: HTTP requests related to "Materials" (raw components).
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional

from app.database import get_db
from app.models import Material, Inventory
from app.schemas.data import MaterialCreate, MaterialUpdate, MaterialResponse, MaterialFilter
from app.services.auth import get_current_user

router = APIRouter()


@router.post("/search", response_model=list[MaterialResponse])
def search_materials(
    filters: MaterialFilter,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(Material)

    if filters.name:
        stmt = stmt.where(Material.material_name.ilike(f"%{filters.name}%"))
    if filters.category:
        stmt = stmt.where(Material.category == filters.category)

    if filters.lowStock:
        low_stock_query = select(Inventory.material_id).where(Inventory.inventory_status == "Low Stock")
        stmt = stmt.where(Material.material_id.in_(low_stock_query))
        
    if filters.critical:
        critical_query = select(Inventory.material_id).where(Inventory.inventory_status == "Critical Stock")
        stmt = stmt.where(Material.material_id.in_(critical_query))
        
    if filters.reorder:
        stmt = stmt.join(Inventory, Material.material_id == Inventory.material_id).where(
            Inventory.available_stock <= Material.reorder_level
        )

    sort_column = getattr(Material, filters.sort, None) if filters.sort else Material.material_id
    if sort_column is not None:
        if filters.order == "desc":
            stmt = stmt.order_by(sort_column.desc())
        else:
            stmt = stmt.order_by(sort_column.asc())

    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{materialId}", response_model=MaterialResponse)
def get_material(materialId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    material = db.scalar(select(Material).where(Material.material_id == materialId))
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    return material


@router.post("/", response_model=MaterialResponse, status_code=201)
def create_material(payload: MaterialCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.scalar(select(Material).where(Material.material_id == payload.material_id)):
        raise HTTPException(status_code=400, detail="Material ID already exists")
        
    material = Material(**payload.model_dump())
    db.add(material)
    db.commit()
    db.refresh(material)
    return material


@router.put("/{materialId}", response_model=MaterialResponse)
def update_material(materialId: str, payload: MaterialUpdate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    material = db.scalar(select(Material).where(Material.material_id == materialId))
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
        
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(material, field, value)
        
    db.commit()
    db.refresh(material)
    return material


@router.delete("/{materialId}", status_code=204)
def delete_material(materialId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    material = db.scalar(select(Material).where(Material.material_id == materialId))
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
        
    db.delete(material)
    db.commit()
    return None
