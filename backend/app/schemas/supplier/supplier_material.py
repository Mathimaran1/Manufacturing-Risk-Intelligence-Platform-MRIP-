from pydantic import BaseModel
from typing import Optional


class SupplierMaterialCreate(BaseModel):
    supplier_material_id: str
    supplier_id: str
    supplier_name: str
    material_id: str
    material_name: str
    unit_price: float
    lead_time: int
    maximum_capacity: int

class SupplierMaterialUpdate(BaseModel):
    supplier_name: Optional[str] = None
    material_name: Optional[str] = None
    unit_price: Optional[float] = None
    lead_time: Optional[int] = None
    maximum_capacity: Optional[int] = None

class SupplierMaterialResponse(BaseModel):
    supplier_material_id: str
    supplier_id: str
    supplier_name: str
    material_id: str
    material_name: str
    unit_price: float
    lead_time: int
    maximum_capacity: int
    class Config:
        from_attributes = True
