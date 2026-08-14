# ==============================================================================
# MRIP - Suppliers Router
# Purpose: HTTP requests related to Suppliers/Vendors.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional
from pydantic import BaseModel

from app.database import get_db
from app.models import Supplier, User
from app.schemas.data import SupplierCreate, SupplierUpdate, SupplierResponse, SupplierFilter
from app.services.auth import get_current_user
from app.services.audit import log_audit_event

router = APIRouter()


@router.get("/quick-directory")
def quick_supplier_directory(db: Session = Depends(get_db)):
    """
    Unauthenticated, minimal-fields supplier list for the login screen's
    quick-login buttons — a chicken-and-egg case, since the real directory
    (POST /search) requires a token the user doesn't have yet at that point.
    Deliberately exposes only supplier_id/supplier_name, nothing sensitive.
    """
    suppliers = db.scalars(select(Supplier).order_by(Supplier.supplier_id.asc()).limit(5)).all()
    return [{"supplier_id": s.supplier_id, "supplier_name": s.supplier_name} for s in suppliers]


@router.post("/search", response_model=list[SupplierResponse])
def search_suppliers(
    filters: SupplierFilter,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(Supplier)

    if filters.name:
        stmt = stmt.where(Supplier.supplier_name.ilike(f"%{filters.name}%"))
    if filters.city:
        stmt = stmt.where(Supplier.city.ilike(f"%{filters.city}%"))
    if filters.state:
        stmt = stmt.where(Supplier.state.ilike(f"%{filters.state}%"))
    if filters.country:
        stmt = stmt.where(Supplier.country == filters.country)
    if filters.status:
        stmt = stmt.where(Supplier.status == filters.status)

    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{supplierId}", response_model=SupplierResponse)
def get_supplier(supplierId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    supplier = db.scalar(select(Supplier).where(Supplier.supplier_id == supplierId))
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")
    return supplier


@router.post("/", response_model=SupplierResponse, status_code=201)
def create_supplier(payload: SupplierCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.scalar(select(Supplier).where(Supplier.supplier_id == payload.supplier_id)):
        raise HTTPException(status_code=400, detail="Supplier ID already exists")
        
    supplier = Supplier(**payload.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


@router.put("/{supplierId}", response_model=SupplierResponse)
def update_supplier(
    supplierId: str, payload: SupplierUpdate, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    supplier = db.scalar(select(Supplier).where(Supplier.supplier_id == supplierId))
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    old_status = supplier.status
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)

    if "status" in payload.model_dump(exclude_unset=True) and supplier.status != old_status:
        log_audit_event(
            db, category="Suppliers", action="Supplier Status Changed",
            performed_by=f"admin ({current_user.username})",
            details=f"{supplier.supplier_name} ({supplierId}) status changed from {old_status} to {supplier.status}.",
            severity="Warning" if supplier.status == "Suspended" else "Info"
        )

    db.commit()
    db.refresh(supplier)
    return supplier


@router.delete("/{supplierId}", status_code=204)
def delete_supplier(supplierId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    supplier = db.scalar(select(Supplier).where(Supplier.supplier_id == supplierId))
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")
        
    db.delete(supplier)
    db.commit()
    return None


class RecommendSupplierRequest(BaseModel):
    material_id: str
    quantity: int

@router.post("/recommend")
def recommend_supplier(payload: RecommendSupplierRequest, db: Session = Depends(get_db), _=Depends(get_current_user)):
    from app.models import SupplierMaterial, Supplier

    candidates = db.scalars(
        select(SupplierMaterial)
        .join(Supplier, SupplierMaterial.supplier_id == Supplier.supplier_id)
        .where(
            SupplierMaterial.material_id == payload.material_id,
            Supplier.status == "Active",
            SupplierMaterial.maximum_capacity >= payload.quantity,
        )
        .order_by(SupplierMaterial.unit_price.asc())
    ).all()

    if not candidates:
        # Nobody qualified — look up every supplier who lists this material at
        # all (regardless of status/capacity) so the caller can show *why*
        # each one was excluded, instead of a bare "no suppliers" dead end.
        all_suppliers_for_material = db.execute(
            select(SupplierMaterial, Supplier.status)
            .join(Supplier, SupplierMaterial.supplier_id == Supplier.supplier_id)
            .where(SupplierMaterial.material_id == payload.material_id)
        ).all()

        excluded = []
        for sm, supplier_status in all_suppliers_for_material:
            if supplier_status != "Active":
                reason = f"Suspended (has {sm.maximum_capacity:,} units capacity)"
            elif sm.maximum_capacity < payload.quantity:
                reason = f"Insufficient capacity ({sm.maximum_capacity:,} available, {payload.quantity:,} needed)"
            else:
                reason = "Excluded"  # shouldn't happen — would have matched the query above
            excluded.append({
                "supplier_id": sm.supplier_id,
                "supplier_name": sm.supplier_name,
                "status": supplier_status,
                "capacity": sm.maximum_capacity,
                "reason": reason,
            })

        message = (
            "No suitable suppliers found"
            if not excluded
            else "No supplier can currently fulfill this quantity — see excluded_suppliers for why"
        )
        return {
            "material_id": payload.material_id,
            "recommendations": [],
            "message": message,
            "excluded_suppliers": excluded,
        }

    recommendations_list = []
    for idx, candidate in enumerate(candidates[:5]):
        total_cost = round(float(candidate.unit_price) * payload.quantity, 2)
        recommendations_list.append({
            "rank": idx + 1,
            "supplier_id": candidate.supplier_id,
            "supplier_name": candidate.supplier_name,
            "unit_price": float(candidate.unit_price),
            "lead_time": candidate.lead_time,
            "capacity": candidate.maximum_capacity,
            "total_cost": total_cost,
        })

    return {
        "material_id": payload.material_id,
        "quantity": payload.quantity,
        "recommendations": recommendations_list,
    }
