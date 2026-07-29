from pydantic import BaseModel
from typing import Optional


class InventoryCreate(BaseModel):
    inventory_id: str
    material_id: str
    material_name: str
    current_stock: int
    reserved_stock: int
    available_stock: int
    inventory_status: str

class InventoryUpdate(BaseModel):
    material_name: Optional[str] = None
    current_stock: Optional[int] = None
    reserved_stock: Optional[int] = None
    available_stock: Optional[int] = None
    inventory_status: Optional[str] = None

class InventoryResponse(BaseModel):
    inventory_id: str
    material_id: str
    material_name: str
    current_stock: int
    reserved_stock: int
    available_stock: int
    inventory_status: str
    class Config:
        from_attributes = True
