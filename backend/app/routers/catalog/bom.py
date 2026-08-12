# ==============================================================================
# MRIP - BOM (Bill of Materials) Router
# Purpose: HTTP requests related to Bill of Materials.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional

from app.database import get_db
from app.models import BOM
from app.schemas.data import BOMCreate, BOMUpdate, BOMResponse, BOMFilter

router = APIRouter()


@router.get("/", response_model=list[BOMResponse])
def get_all_boms(product_id: Optional[str] = Query(None), db: Session = Depends(get_db)):
    """Fetch BOM items, optionally filtered by product_id."""
    stmt = select(BOM)
    if product_id:
        stmt = stmt.where(BOM.product_id == product_id)
    return db.scalars(stmt).all()


@router.post("/search", response_model=list[BOMResponse])
def search_bom(
    filters: BOMFilter,
    db: Session = Depends(get_db),
):
    stmt = select(BOM)

    if filters.productId:
        stmt = stmt.where(BOM.product_id == filters.productId)
    if filters.materialId:
        stmt = stmt.where(BOM.material_id == filters.materialId)
    if filters.productName:
        stmt = stmt.where(BOM.product_name.ilike(f"%{filters.productName}%"))
    if filters.materialName:
        stmt = stmt.where(BOM.material_name.ilike(f"%{filters.materialName}%"))

    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{bomId}", response_model=BOMResponse)
def get_bom(bomId: str, db: Session = Depends(get_db)):
    bom = db.scalar(select(BOM).where(BOM.bom_id == bomId))
    if not bom:
        raise HTTPException(status_code=404, detail="BOM entry not found")
    return bom


@router.post("/", response_model=SalesOrderResponse if False else BOMResponse, status_code=201)
def create_bom(payload: BOMCreate, db: Session = Depends(get_db)):
    if db.scalar(select(BOM).where(BOM.bom_id == payload.bom_id)):
        raise HTTPException(status_code=400, detail="BOM ID already exists")
        
    bom = BOM(**payload.model_dump())
    db.add(bom)
    db.commit()
    db.refresh(bom)
    return bom
