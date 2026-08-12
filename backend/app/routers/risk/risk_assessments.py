# ==============================================================================
# MRIP - Risk Assessments Router
# Purpose: Risk logic, evaluations, LLM Q&A, and Multi-Model ML Predictions.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import Optional, Dict, Any

from app.database import get_db
from app.models import RiskAssessment
from app.schemas.data import (
    RiskAssessmentCreate, RiskAssessmentUpdate, RiskAssessmentResponse, RiskAssessmentFilter,
    LLMQueryRequest, LLMQueryResponse
)
from app.schemas.risk.ml import MLSupplierPredictRequest, MLProductionPredictRequest
from app.services.auth import get_current_user
from app.services.risk import (
    evaluate_order_risk, build_supply_chain_graph, analyze_root_cause, llm_answer_question,
    predict_supplier_risk_ml, predict_production_risk_ml
)

router = APIRouter()


@router.post("/evaluate/{sales_order_id}", response_model=RiskAssessmentResponse)
def evaluate_risk_endpoint(sales_order_id: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    try:
        return evaluate_order_risk(sales_order_id, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/graph-root-cause/{sales_order_id}")
def get_graph_root_cause_endpoint(sales_order_id: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    graph = build_supply_chain_graph(sales_order_id, db)
    root_info = analyze_root_cause(graph)
    return {
        "sales_order_id": sales_order_id,
        "root_cause": root_info["root_cause"],
        "estimated_delay_days": root_info["delay_days"],
        "has_bottleneck": root_info["has_bottleneck"],
        "dependency_graph": graph
    }


@router.post("/ask-llm", response_model=LLMQueryResponse)
def ask_llm_assistant(payload: LLMQueryRequest, db: Session = Depends(get_db)):
    try:
        chat_hist = [msg.model_dump() for msg in payload.chat_history] if payload.chat_history else None
        return llm_answer_question(
            question=payload.question,
            sales_order_id=payload.sales_order_id,
            mode=payload.mode or "universal",
            chat_history=chat_hist,
            db=db
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================
# MULTI-MODEL ML PREDICTION ENDPOINTS
# ==========================================

@router.post("/ml-predict-supplier")
def predict_supplier_ml_endpoint(payload: MLSupplierPredictRequest, _=Depends(get_current_user)):
    """
    Predicts Supplier Risk using 4 distinct ML Models (RandomForest, GradientBoosting,
    LogisticRegression, ExtraTrees) and returns Ensemble Soft-Voting Consensus.
    """
    try:
        return predict_supplier_risk_ml(
            trust_score=payload.trust_score,
            total_orders=payload.total_orders or 10,
            rejected_orders=payload.rejected_orders or 0,
            counter_proposals=payload.counter_proposals or 0,
            lead_time=payload.lead_time or 7,
            order_quantity=payload.order_quantity or 100
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ml-predict-production")
def predict_production_ml_endpoint(payload: MLProductionPredictRequest, _=Depends(get_current_user)):
    """
    Predicts Production Risk using 4 distinct ML Models (RandomForest, GradientBoosting,
    LogisticRegression, ExtraTrees) and returns Ensemble Soft-Voting Consensus.
    """
    try:
        return predict_production_risk_ml(
            shortage_ratio=payload.shortage_ratio,
            available_stock=payload.available_stock,
            reorder_level=payload.reorder_level or 100,
            safety_stock=payload.safety_stock or 50,
            bom_item_count=payload.bom_item_count or 3
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/ml-model-performance")
def get_ml_performance_endpoint(_=Depends(get_current_user)):
    """
    Returns accuracy metrics across all 4 ML models for both Supplier and Production risk engines.
    """
    import os, joblib
    MODEL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ml_models"))
    sup_path = os.path.join(MODEL_DIR, "supplier_models.joblib")
    prod_path = os.path.join(MODEL_DIR, "production_models.joblib")

    sup_metrics = joblib.load(sup_path)["metrics"] if os.path.exists(sup_path) else {}
    prod_metrics = joblib.load(prod_path)["metrics"] if os.path.exists(prod_path) else {}

    return {
        "supplier_risk_models": sup_metrics,
        "production_risk_models": prod_metrics
    }


# ==========================================
# STANDARD CRUD ENDPOINTS
# ==========================================

@router.post("/search", response_model=list[RiskAssessmentResponse])
def search_risks(
    filters: RiskAssessmentFilter,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(RiskAssessment)

    if filters.purchaseOrderId:
        stmt = stmt.where(RiskAssessment.purchase_order_id == filters.purchaseOrderId)
    if filters.riskLevel:
        stmt = stmt.where(RiskAssessment.risk_level == filters.riskLevel)
    if filters.overallRiskGreaterThan is not None:
        stmt = stmt.where(RiskAssessment.overall_risk > filters.overallRiskGreaterThan)
    if filters.recommendation:
        stmt = stmt.where(RiskAssessment.recommendation.ilike(f"%{filters.recommendation}%"))

    stmt = stmt.order_by(RiskAssessment.assessment_date.desc())
    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{riskId}", response_model=RiskAssessmentResponse)
def get_risk(riskId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    risk = db.scalar(select(RiskAssessment).where(RiskAssessment.risk_id == riskId))
    if not risk:
        raise HTTPException(status_code=404, detail="Risk assessment not found")
    return risk


@router.post("/", response_model=RiskAssessmentResponse, status_code=201)
def create_risk(payload: RiskAssessmentCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.scalar(select(RiskAssessment).where(RiskAssessment.risk_id == payload.risk_id)):
        raise HTTPException(status_code=400, detail="Risk ID already exists")
        
    risk = RiskAssessment(**payload.model_dump())
    db.add(risk)
    db.commit()
    db.refresh(risk)
    return risk


@router.put("/{riskId}", response_model=RiskAssessmentResponse)
def update_risk(riskId: str, payload: RiskAssessmentUpdate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    risk = db.scalar(select(RiskAssessment).where(RiskAssessment.risk_id == riskId))
    if not risk:
        raise HTTPException(status_code=404, detail="Risk assessment not found")
        
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(risk, field, value)
        
    db.commit()
    db.refresh(risk)
    return risk


@router.delete("/{riskId}", status_code=204)
def delete_risk(riskId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    risk = db.scalar(select(RiskAssessment).where(RiskAssessment.risk_id == riskId))
    if not risk:
        raise HTTPException(status_code=404, detail="Risk assessment not found")
        
    db.delete(risk)
    db.commit()
    return None


@router.post("/analyze")
def analyze_risks(db: Session = Depends(get_db), _=Depends(get_current_user)):
    total = db.scalar(select(func.count(RiskAssessment.risk_id)))
    critical = db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "Critical"))
    high = db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "High"))
    medium = db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "Medium"))
    low = db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "Low"))

    avg_risk = db.scalar(select(func.avg(RiskAssessment.overall_risk))) or 0

    return {
        "message": "Risk analysis completed",
        "total_assessments": total,
        "average_overall_risk": round(float(avg_risk), 2),
        "distribution": {
            "critical": critical,
            "high": high,
            "medium": medium,
            "low": low,
        },
        "action_required": (critical or 0) + (high or 0),
    }
