from sqlalchemy import Column, String, DateTime, func
from app.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    audit_id     = Column(String(20), primary_key=True)
    category     = Column(String(50), nullable=False)
    action       = Column(String(200), nullable=False)
    performed_by = Column(String(100), nullable=False)
    details      = Column(String(1000), nullable=False)
    severity     = Column(String(20), nullable=False, default="Info")
    created_at   = Column(DateTime, nullable=False, server_default=func.now())
