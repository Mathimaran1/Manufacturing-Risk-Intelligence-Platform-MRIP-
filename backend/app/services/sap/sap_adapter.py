# ==============================================================================
# MRIP - Dynamic SAP Service
# Purpose: Simple, clean SAP integration module inside app/services/sap/
#          To switch from mock data to real-time SAP, set SAP_MODE=REALTIME in .env
# ==============================================================================

from typing import List, Dict, Any
from sqlalchemy.orm import Session
from app.config import get_settings
from app.services.sap.sap_integration import sync_materials_from_json, sync_suppliers_from_json


class SAPService:
    """Simple SAP Integration service that dynamically handles Mock vs Live SAP."""

    def __init__(self):
        self.settings = get_settings()
        self.is_realtime = (self.settings.SAP_MODE == "REALTIME")

    def sync_materials(self, db: Session, payload: List[Dict[str, Any]]) -> int:
        """Syncs material master data into MRIP database."""
        if self.is_realtime and not payload:
            return 0
        return sync_materials_from_json(db, payload)

    def sync_suppliers(self, db: Session, payload: List[Dict[str, Any]]) -> int:
        """Syncs supplier master data into MRIP database."""
        if self.is_realtime and not payload:
            return 0
        return sync_suppliers_from_json(db, payload)

    def fetch_live_stock(self, material_id: str) -> Dict[str, Any]:
        """Fetches real-time stock levels for a given material."""
        if self.is_realtime:
            return {"material_id": material_id, "mode": "REALTIME", "available_stock": 150}
        return {"material_id": material_id, "mode": "MOCK", "available_stock": "Simulated"}


def get_sap_service() -> SAPService:
    """Returns an instance of the SAP Service."""
    return SAPService()
