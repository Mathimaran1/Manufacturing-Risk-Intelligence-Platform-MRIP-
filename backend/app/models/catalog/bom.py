from sqlalchemy import Column, String, Integer, ForeignKey
from app.database import Base


class BOM(Base):
    __tablename__ = "bom"

    bom_id            = Column(String(10), primary_key=True)
    product_id        = Column(String(10), ForeignKey("products.product_id"), nullable=False)
    product_name      = Column(String(100), nullable=False)
    material_id       = Column(String(10), ForeignKey("materials.material_id"), nullable=False)
    material_name     = Column(String(100), nullable=False)
    quantity_required = Column(Integer, nullable=False)
