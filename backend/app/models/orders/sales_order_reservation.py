from sqlalchemy import Column, String, Integer, ForeignKey, UniqueConstraint
from app.database import Base


class SalesOrderReservation(Base):
    """
    Tracks how much of a material's shared inventory pool has actually been
    claimed for one specific sales order. Inventory.reserved_stock is a
    single running total shared across every order and is never decremented,
    so it can't say which order a given unit belongs to — reusing it as
    proof of coverage lets one order's historical claim silently "cover"
    an unrelated order's shortage too. This ledger is the per-order source
    of truth that reserved_stock alone can't provide.
    """
    __tablename__ = "sales_order_reservations"
    __table_args__ = (
        UniqueConstraint("sales_order_id", "material_id", name="uq_sales_order_reservation"),
    )

    id                = Column(Integer, primary_key=True, autoincrement=True)
    sales_order_id    = Column(String(10), ForeignKey("sales_orders.sales_order_id"), nullable=False)
    material_id       = Column(String(10), ForeignKey("materials.material_id"), nullable=False)
    quantity_reserved = Column(Integer, nullable=False, default=0)
