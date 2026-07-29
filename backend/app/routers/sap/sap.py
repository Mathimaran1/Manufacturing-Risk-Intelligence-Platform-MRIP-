# ==============================================================================
# MRIP - SAP / External Data Integration Router
# Purpose: External integration endpoints for SAP data sync.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional

from app.database import get_db
from app.services.auth import get_current_user
from app.services.sap import get_sap_service

router = APIRouter()


@router.post("/sync/materials")
def sync_materials(
    payload: Optional[List[Dict[str, Any]]] = None, 
    db: Session = Depends(get_db), 
    _=Depends(get_current_user)
):
    sap_service = get_sap_service()
    try:
        updated_count = sap_service.sync_materials(db, payload or [])
        return {"message": "Materials synced successfully", "records_processed": updated_count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sync/suppliers")
def sync_suppliers(
    payload: Optional[List[Dict[str, Any]]] = None, 
    db: Session = Depends(get_db), 
    _=Depends(get_current_user)
):
    sap_service = get_sap_service()
    try:
        updated_count = sap_service.sync_suppliers(db, payload or [])
        return {"message": "Suppliers synced successfully", "records_processed": updated_count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stock/{material_id}")
def fetch_live_stock(
    material_id: str,
    _=Depends(get_current_user)
):
    sap_service = get_sap_service()
    try:
        stock_info = sap_service.fetch_live_stock(material_id)
        return stock_info
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
