from pydantic import BaseModel
from typing import Optional
from datetime import date


class RiskAssessmentCreate(BaseModel):
    risk_id: str
    purchase_order_id: str
    supply_risk: int
    production_risk: int
    business_impact: int
    overall_risk: float
    risk_level: str
    recommendation: str
    assessment_date: date

class RiskAssessmentUpdate(BaseModel):
    supply_risk: Optional[int] = None
    production_risk: Optional[int] = None
    business_impact: Optional[int] = None
    overall_risk: Optional[float] = None
    risk_level: Optional[str] = None
    recommendation: Optional[str] = None
    assessment_date: Optional[date] = None

class RiskAssessmentResponse(BaseModel):
    risk_id: str
    sales_order_id: Optional[str] = None
    purchase_order_id: Optional[str] = None
    supply_risk: int
    production_risk: int
    business_impact: int
    overall_risk: float
    risk_level: str
    recommendation: str
    root_cause: Optional[str] = None
    revenue_at_risk: Optional[float] = 0.0
    procurement_cost: Optional[float] = 0.0
    projected_profit: Optional[float] = 0.0
    profit_formula: Optional[str] = None
    delay_days: Optional[int] = 0
    assessment_date: date
    class Config:
        from_attributes = True
