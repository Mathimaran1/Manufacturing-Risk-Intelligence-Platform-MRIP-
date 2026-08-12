from pydantic import BaseModel
from datetime import datetime


class AuditLogCreate(BaseModel):
    category: str
    action: str
    performed_by: str
    details: str
    severity: str = "Info"


class AuditLogResponse(BaseModel):
    audit_id: str
    category: str
    action: str
    performed_by: str
    details: str
    severity: str
    created_at: datetime

    class Config:
        from_attributes = True
