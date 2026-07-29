from sqlalchemy import Column, String, Integer, ForeignKey
from app.database import Base


class Inventory(Base):
    __tablename__ = "inventory"

    inventory_id     = Column(String(10), primary_key=True)
    material_id      = Column(String(10), ForeignKey("materials.material_id"), nullable=False)
    material_name    = Column(String(100), nullable=False)
    current_stock    = Column(Integer, nullable=False)
    reserved_stock   = Column(Integer, nullable=False)
    available_stock  = Column(Integer, nullable=False)
    inventory_status = Column(String(20), nullable=False)
