from sqlalchemy import Column, String, DateTime, ForeignKey
from app.database import Base


class Notification(Base):
    __tablename__ = "notifications"

    notification_id   = Column(String(10), primary_key=True)
    risk_id           = Column(String(10), ForeignKey("risk_assessments.risk_id"), nullable=False)
    # Nullable: a Critical/High risk alert can legitimately exist because NO
    # purchase order has been issued at all — there is no PO to reference in
    # that case, and that absence is exactly what the alert is about.
    purchase_order_id = Column(String(10), ForeignKey("purchase_orders.purchase_order_id"), nullable=True)
    message           = Column(String, nullable=False)
    notification_date = Column(DateTime, nullable=False)
    status            = Column(String(20), nullable=False, default="Unread")
