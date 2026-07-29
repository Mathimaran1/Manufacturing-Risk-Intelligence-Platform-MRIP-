# ==============================================================================
# MRIP - Supplier Materials Router
# Purpose: Mapping between Suppliers and Materials.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional

from app.database import get_db
from app.models import SupplierMaterial
from app.schemas.data import SupplierMaterialCreate, SupplierMaterialUpdate, SupplierMaterialResponse, SupplierMaterialFilter
from app.services.auth import get_current_user

router = APIRouter()


@router.post("/search", response_model=list[SupplierMaterialResponse])
def search_supplier_materials(
    filters: SupplierMaterialFilter,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(SupplierMaterial)

    if filters.supplierId:
        stmt = stmt.where(SupplierMaterial.supplier_id == filters.supplierId)
    if filters.materialId:
        stmt = stmt.where(SupplierMaterial.material_id == filters.materialId)
    if filters.leadTimeLessThan is not None:
        stmt = stmt.where(SupplierMaterial.lead_time < filters.leadTimeLessThan)
    if filters.priceLessThan is not None:
        stmt = stmt.where(SupplierMaterial.unit_price < filters.priceLessThan)

    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{supplierMaterialId}", response_model=SupplierMaterialResponse)
def get_supplier_material(supplierMaterialId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    sm = db.scalar(select(SupplierMaterial).where(SupplierMaterial.supplier_material_id == supplierMaterialId))
    if not sm:
        raise HTTPException(status_code=404, detail="Supplier material not found")
    return sm


@router.post("/", response_model=SupplierMaterialResponse, status_code=201)
def create_supplier_material(payload: SupplierMaterialCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.scalar(select(SupplierMaterial).where(SupplierMaterial.supplier_material_id == payload.supplier_material_id)):
        raise HTTPException(status_code=400, detail="Supplier material ID already exists")
        
    sm = SupplierMaterial(**payload.model_dump())
    db.add(sm)
    db.commit()
    db.refresh(sm)
    return sm


@router.put("/{supplierMaterialId}", response_model=SupplierMaterialResponse)
def update_supplier_material(supplierMaterialId: str, payload: SupplierMaterialUpdate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    sm = db.scalar(select(SupplierMaterial).where(SupplierMaterial.supplier_material_id == supplierMaterialId))
    if not sm:
        raise HTTPException(status_code=404, detail="Supplier material not found")
        
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(sm, field, value)
        
    db.commit()
    db.refresh(sm)
    return sm


@router.delete("/{supplierMaterialId}", status_code=204)
def delete_supplier_material(supplierMaterialId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    sm = db.scalar(select(SupplierMaterial).where(SupplierMaterial.supplier_material_id == supplierMaterialId))
    if not sm:
        raise HTTPException(status_code=404, detail="Supplier material not found")
        
    db.delete(sm)
    db.commit()
    return None
