from sqlalchemy import Column, String, Integer, Numeric, ForeignKey
from app.database import Base


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    purchase_order_item_id = Column(String(20), primary_key=True)
    purchase_order_id      = Column(String(10), ForeignKey("purchase_orders.purchase_order_id"), nullable=False)
    material_id            = Column(String(10), ForeignKey("materials.material_id"), nullable=False)
    material_name          = Column(String(100), nullable=False)
    product_id             = Column(String(10), ForeignKey("products.product_id"), nullable=False)
    product_name           = Column(String(100), nullable=False)
    quantity               = Column(Integer, nullable=False)
    unit_price             = Column(Numeric(12, 2), nullable=False)
    total_price            = Column(Numeric(14, 2), nullable=False)
