from pydantic import BaseModel
from typing import Optional


class PurchaseOrderItemCreate(BaseModel):
    purchase_order_item_id: str
    purchase_order_id: str
    material_id: str
    material_name: str
    product_id: str
    product_name: str
    quantity: int
    unit_price: float
    total_price: float

class PurchaseOrderItemUpdate(BaseModel):
    material_name: Optional[str] = None
    product_name: Optional[str] = None
    quantity: Optional[int] = None
    unit_price: Optional[float] = None
    total_price: Optional[float] = None

class PurchaseOrderItemResponse(BaseModel):
    purchase_order_item_id: str
    purchase_order_id: str
    material_id: str
    material_name: str
    product_id: str
    product_name: str
    quantity: int
    unit_price: float
    total_price: float
    class Config:
        from_attributes = True
