from sqlalchemy import Column, String, Integer, Numeric
from app.database import Base


class Material(Base):
    __tablename__ = "materials"

    material_id   = Column(String(10), primary_key=True)
    material_name = Column(String(100), nullable=False)
    category      = Column(String(50), nullable=False)
    unit          = Column(String(20), nullable=False)
    unit_cost     = Column(Numeric(12, 2), nullable=False)
    reorder_level = Column(Integer, nullable=False)
    safety_stock  = Column(Integer, nullable=False)
