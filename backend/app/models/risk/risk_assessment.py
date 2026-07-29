from sqlalchemy import Column, String, Integer, Numeric, Date, ForeignKey, Float
from app.database import Base


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    risk_id           = Column(String(10), primary_key=True)
    sales_order_id    = Column(String(10), ForeignKey("sales_orders.sales_order_id"), nullable=True)
    purchase_order_id = Column(String(10), ForeignKey("purchase_orders.purchase_order_id"), nullable=True)
    supply_risk       = Column(Integer, nullable=False, default=0)
    production_risk   = Column(Integer, nullable=False, default=0)
    business_impact   = Column(Integer, nullable=False, default=0)
    overall_risk      = Column(Numeric(6, 2), nullable=False)
    risk_level        = Column(String(20), nullable=False)
    recommendation    = Column(String(500), nullable=False)
    root_cause        = Column(String(500), nullable=True)
    revenue_at_risk   = Column(Float, nullable=True, default=0.0)
    procurement_cost  = Column(Float, nullable=True, default=0.0)
    projected_profit  = Column(Float, nullable=True, default=0.0)
    profit_formula    = Column(String(500), nullable=True)
    delay_days        = Column(Integer, nullable=True, default=0)
    assessment_date   = Column(Date, nullable=False)
