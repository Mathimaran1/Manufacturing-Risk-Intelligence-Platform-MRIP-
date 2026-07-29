from pydantic import BaseModel
from typing import Optional


class SupplierCreate(BaseModel):
    supplier_id: str
    supplier_name: str
    email: Optional[str] = None
    phone_number: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: str = "India"
    status: str = "Active"

class SupplierUpdate(BaseModel):
    supplier_name: Optional[str] = None
    email: Optional[str] = None
    phone_number: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    status: Optional[str] = None

class SupplierResponse(BaseModel):
    supplier_id: str
    supplier_name: str
    email: Optional[str] = None
    phone_number: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: str
    status: str
    trust_score: float = 100.0
    total_orders: int = 0
    completed_orders: int = 0
    rejected_orders: int = 0
    counter_proposals: int = 0
    class Config:
        from_attributes = True
