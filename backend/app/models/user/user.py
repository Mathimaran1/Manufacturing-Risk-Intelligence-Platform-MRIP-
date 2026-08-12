from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey
from sqlalchemy.sql import func
from app.database import Base


class User(Base):
    __tablename__ = "users"

    user_id       = Column("user_id", Integer, primary_key=True, index=True)
    username      = Column(String(50), unique=True, nullable=False)
    email         = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name     = Column(String(100))
    role          = Column(String(20), nullable=False, default="viewer")
    is_active     = Column(Boolean, nullable=False, default=True)
    # Set only for role == "supplier" accounts — links the login identity to
    # the business Supplier record so PO/counter-proposal endpoints can be
    # scoped to "this supplier's own data only".
    supplier_id   = Column(String(10), ForeignKey("suppliers.supplier_id"), nullable=True)
    created_at    = Column(DateTime, nullable=False, server_default=func.now())
    updated_at    = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())
