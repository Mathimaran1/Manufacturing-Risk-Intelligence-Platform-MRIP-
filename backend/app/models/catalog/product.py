from sqlalchemy import Column, String, Numeric
from app.database import Base


class Product(Base):
    __tablename__ = "products"

    product_id   = Column(String(10), primary_key=True)
    product_name = Column(String(100), nullable=False)
    category     = Column(String(50), nullable=False)
    unit_price   = Column(Numeric(12, 2), nullable=False)
