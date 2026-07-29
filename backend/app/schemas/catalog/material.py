from pydantic import BaseModel
from typing import Optional


class MaterialCreate(BaseModel):
    material_id: str
    material_name: str
    category: str
    unit: str
    unit_cost: float
    reorder_level: int
    safety_stock: int

class MaterialUpdate(BaseModel):
    material_name: Optional[str] = None
    category: Optional[str] = None
    unit: Optional[str] = None
    unit_cost: Optional[float] = None
    reorder_level: Optional[int] = None
    safety_stock: Optional[int] = None

class MaterialResponse(BaseModel):
    material_id: str
    material_name: str
    category: str
    unit: str
    unit_cost: float
    reorder_level: int
    safety_stock: int
    class Config:
        from_attributes = True
