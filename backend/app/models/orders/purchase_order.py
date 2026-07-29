from sqlalchemy import Column, String, Date, ForeignKey, Integer, Float
from app.database import Base


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    purchase_order_id      = Column(String(10), primary_key=True)
    sales_order_id         = Column(String(10), ForeignKey("sales_orders.sales_order_id"), nullable=False)
    supplier_id            = Column(String(10), ForeignKey("suppliers.supplier_id"), nullable=False)
    supplier_name          = Column(String(100), nullable=False)
    order_date             = Column(Date, nullable=False)
    expected_delivery_date = Column(Date, nullable=False)
    status                 = Column(String(30), nullable=False)

    # Counter Proposal & Rejection Fields
    proposed_quantity      = Column(Integer, nullable=True)
    proposed_delivery_date = Column(Date, nullable=True)
    proposed_unit_price    = Column(Float, nullable=True)
    counter_proposal_notes = Column(String(500), nullable=True)
    rejection_reason       = Column(String(500), nullable=True)
