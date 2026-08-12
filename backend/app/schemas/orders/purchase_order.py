from pydantic import BaseModel
from typing import Optional
from datetime import date


class PurchaseOrderCreate(BaseModel):
    purchase_order_id: str
    sales_order_id: str
    supplier_id: str
    supplier_name: str
    order_date: Optional[date] = None
    expected_delivery_date: Optional[date] = None
    status: str = "Pending"
    counter_proposal_notes: Optional[str] = "Awaiting supplier confirmation"

class PurchaseOrderUpdate(BaseModel):
    sales_order_id: Optional[str] = None
    supplier_id: Optional[str] = None
    supplier_name: Optional[str] = None
    order_date: Optional[date] = None
    expected_delivery_date: Optional[date] = None
    status: Optional[str] = None

class PurchaseOrderResponse(BaseModel):
    purchase_order_id: str
    sales_order_id: str
    supplier_id: str
    supplier_name: str
    order_date: date
    expected_delivery_date: date
    status: str
    proposed_quantity: Optional[int] = None
    proposed_delivery_date: Optional[date] = None
    proposed_unit_price: Optional[float] = None
    counter_proposal_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    class Config:
        from_attributes = True


class CounterProposalRequest(BaseModel):
    proposed_quantity: Optional[int] = None
    proposed_delivery_date: Optional[date] = None
    proposed_unit_price: Optional[float] = None
    notes: Optional[str] = None


class PORejectionRequest(BaseModel):
    reason: Optional[str] = "Supplier unable to fulfill"
