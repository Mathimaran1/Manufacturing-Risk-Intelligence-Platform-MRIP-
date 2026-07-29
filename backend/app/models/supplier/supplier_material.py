from sqlalchemy import Column, String, Integer, Numeric, ForeignKey
from app.database import Base


class SupplierMaterial(Base):
    __tablename__ = "supplier_materials"

    supplier_material_id = Column(String(10), primary_key=True)
    supplier_id          = Column(String(10), ForeignKey("suppliers.supplier_id"), nullable=False)
    supplier_name        = Column(String(100), nullable=False)
    material_id          = Column(String(10), ForeignKey("materials.material_id"), nullable=False)
    material_name        = Column(String(100), nullable=False)
    unit_price           = Column(Numeric(12, 2), nullable=False)
    lead_time            = Column(Integer, nullable=False)
    maximum_capacity     = Column(Integer, nullable=False)
