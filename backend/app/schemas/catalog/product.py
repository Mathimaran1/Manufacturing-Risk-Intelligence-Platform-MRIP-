from pydantic import BaseModel
from typing import Optional


class ProductCreate(BaseModel):
    product_id: str
    product_name: str
    category: str
    unit_price: float

class ProductUpdate(BaseModel):
    product_name: Optional[str] = None
    category: Optional[str] = None
    unit_price: Optional[float] = None

class ProductResponse(BaseModel):
    product_id: str
    product_name: str
    category: str
    unit_price: float
    class Config:
        from_attributes = True
