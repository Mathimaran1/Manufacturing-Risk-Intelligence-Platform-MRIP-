from pydantic import BaseModel
from typing import Optional, Dict, Any


class MLSupplierPredictRequest(BaseModel):
    trust_score: float
    total_orders: Optional[int] = 10
    rejected_orders: Optional[int] = 0
    counter_proposals: Optional[int] = 0
    lead_time: Optional[int] = 7
    order_quantity: Optional[int] = 100


class MLProductionPredictRequest(BaseModel):
    shortage_ratio: float
    available_stock: int
    reorder_level: Optional[int] = 100
    safety_stock: Optional[int] = 50
    bom_item_count: Optional[int] = 3
