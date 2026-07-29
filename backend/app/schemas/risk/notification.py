from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class NotificationCreate(BaseModel):
    notification_id: str
    risk_id: str
    purchase_order_id: str
    message: str
    notification_date: datetime
    status: str = "Unread"

class NotificationUpdate(BaseModel):
    message: Optional[str] = None
    notification_date: Optional[datetime] = None
    status: Optional[str] = None

class NotificationResponse(BaseModel):
    notification_id: str
    risk_id: str
    purchase_order_id: str
    message: str
    notification_date: datetime
    status: str
    class Config:
        from_attributes = True
