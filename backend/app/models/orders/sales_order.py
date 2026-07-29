from sqlalchemy import Column, String, Integer, Date, ForeignKey
from app.database import Base


class SalesOrder(Base):
    __tablename__ = "sales_orders"

    sales_order_id         = Column(String(10), primary_key=True)
    customer_name          = Column(String(100), nullable=False)
    customer_email         = Column(String(100))
    product_id             = Column(String(10), ForeignKey("products.product_id"), nullable=False)
    product_name           = Column(String(100), nullable=False)
    order_quantity         = Column(Integer, nullable=False)
    order_date             = Column(Date, nullable=False)
    required_delivery_date = Column(Date, nullable=False)
    status                 = Column(String(20), nullable=False)
