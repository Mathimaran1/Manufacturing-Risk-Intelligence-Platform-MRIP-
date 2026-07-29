# ==============================================================================
# MRIP - Products Router
# Purpose: HTTP requests related to "Products" (finished goods).
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional

from app.database import get_db
from app.models import Product
from app.schemas.data import ProductCreate, ProductUpdate, ProductResponse, ProductFilter
from app.services.auth import get_current_user

router = APIRouter()


@router.post("/search", response_model=list[ProductResponse])
def search_products(
    filters: ProductFilter,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(Product)

    if filters.name:
        stmt = stmt.where(Product.product_name.ilike(f"%{filters.name}%"))
        
    if filters.category:
        stmt = stmt.where(Product.category == filters.category)

    sort_column = getattr(Product, filters.sort, None) if filters.sort else Product.product_id
    if sort_column is not None:
        if filters.order == "desc":
            stmt = stmt.order_by(sort_column.desc())
        else:
            stmt = stmt.order_by(sort_column.asc())

    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{productId}", response_model=ProductResponse)
def get_product(productId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    product = db.scalar(select(Product).where(Product.product_id == productId))
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.post("/", response_model=ProductResponse, status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.scalar(select(Product).where(Product.product_id == payload.product_id)):
        raise HTTPException(status_code=400, detail="Product ID already exists")
        
    product = Product(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.put("/{productId}", response_model=ProductResponse)
def update_product(productId: str, payload: ProductUpdate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    product = db.scalar(select(Product).where(Product.product_id == productId))
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
        
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
        
    db.commit()
    db.refresh(product)
    return product


@router.delete("/{productId}", status_code=204)
def delete_product(productId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    product = db.scalar(select(Product).where(Product.product_id == productId))
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
        
    db.delete(product)
    db.commit()
    return None
