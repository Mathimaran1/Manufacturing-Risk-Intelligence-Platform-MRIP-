from pydantic import BaseModel
from typing import Optional
from datetime import date


class SalesOrderCreate(BaseModel):
    sales_order_id: str
    customer_name: str
    customer_email: Optional[str] = None
    product_id: str
    product_name: str
    order_quantity: int
    order_date: date
    required_delivery_date: date
    status: str = "Pending"

class SalesOrderUpdate(BaseModel):
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    product_id: Optional[str] = None
    product_name: Optional[str] = None
    order_quantity: Optional[int] = None
    order_date: Optional[date] = None
    required_delivery_date: Optional[date] = None
    status: Optional[str] = None

class SalesOrderResponse(BaseModel):
    sales_order_id: str
    customer_name: str
    customer_email: Optional[str] = None
    product_id: str
    product_name: str
    order_quantity: int
    order_date: date
    required_delivery_date: date
    status: str
    class Config:
        from_attributes = True
