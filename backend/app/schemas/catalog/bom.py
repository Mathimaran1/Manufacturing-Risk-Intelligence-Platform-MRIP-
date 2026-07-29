from pydantic import BaseModel
from typing import Optional


class BOMCreate(BaseModel):
    bom_id: str
    product_id: str
    product_name: str
    material_id: str
    material_name: str
    quantity_required: int

class BOMUpdate(BaseModel):
    product_id: Optional[str] = None
    product_name: Optional[str] = None
    material_id: Optional[str] = None
    material_name: Optional[str] = None
    quantity_required: Optional[int] = None

class BOMResponse(BaseModel):
    bom_id: str
    product_id: str
    product_name: str
    material_id: str
    material_name: str
    quantity_required: int
    class Config:
        from_attributes = True
