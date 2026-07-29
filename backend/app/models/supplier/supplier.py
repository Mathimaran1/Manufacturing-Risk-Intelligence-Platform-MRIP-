from sqlalchemy import Column, String, Float, Integer
from app.database import Base


class Supplier(Base):
    __tablename__ = "suppliers"

    supplier_id       = Column(String(10), primary_key=True)
    supplier_name     = Column(String(100), nullable=False)
    email             = Column(String(100))
    phone_number      = Column(String(20))
    city              = Column(String(50))
    state             = Column(String(50))
    country           = Column(String(50), nullable=False, default="India")
    status            = Column(String(20), nullable=False, default="Active")
    trust_score       = Column(Float, nullable=False, default=100.0)
    total_orders      = Column(Integer, nullable=False, default=0)
    completed_orders  = Column(Integer, nullable=False, default=0)
    rejected_orders   = Column(Integer, nullable=False, default=0)
    counter_proposals = Column(Integer, nullable=False, default=0)
