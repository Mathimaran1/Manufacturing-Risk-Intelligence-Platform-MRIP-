# ==============================================================================
# MRIP - B1 Supply Risk Analysis Engine (Hybrid Rule & ML Ensemble)
# Purpose: Evaluates supplier trust scores, capacity, PO penalties,
#          and combines them with 4 Multi-Model ML Ensemble predictions.
# ==============================================================================

from typing import List
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models import Supplier, PurchaseOrder
from app.services.risk.ml_supplier_risk_engine import predict_supplier_risk_ml



def calculate_supply_risk(pos: List[PurchaseOrder], db: Session) -> int:
    """
    Calculates Hybrid B1 Supply Risk (0 to 100):
    - Rule-based evaluation (Trust Score + PO status penalties).
    - Multi-Model ML Ensemble prediction (RandomForest, GradientBoosting, LogisticReg, ExtraTrees).
    - Blends Rule & ML predictions for max precision.
    """
    if not pos:
        return 10  # Baseline supply risk when no PO is allocated

    sub_scores = []
    for po in pos:
        sup = db.scalar(select(Supplier).where(Supplier.supplier_id == po.supplier_id))
        trust_score = sup.trust_score if sup else 100.0
        total_orders = sup.total_orders if sup else 10
        rejected_orders = sup.rejected_orders if sup else 0
        counter_proposals = sup.counter_proposals if sup else 0

        # 1. Heuristic Risk Score
        trust_risk = (100.0 - trust_score)
        status_penalty = 0
        if po.status == "Rejected":
            status_penalty = 50
        elif po.status == "Counter Proposed":
            status_penalty = 30
        elif po.status == "Pending":
            status_penalty = 15

        heuristic_risk = min(100, int((trust_risk * 0.5) + status_penalty))

        # 2. Multi-Model ML Ensemble Prediction Score
        ml_result = predict_supplier_risk_ml(
            trust_score=trust_score,
            total_orders=total_orders,
            rejected_orders=rejected_orders,
            counter_proposals=counter_proposals
        )
        ml_score = ml_result["ensemble_risk_score"]

        # Hybrid blend (50% Heuristic Rule + 50% ML Ensemble Consensus)
        hybrid_risk = int(min(100, max(0, 0.5 * heuristic_risk + 0.5 * ml_score)))
        sub_scores.append(hybrid_risk)

    return int(sum(sub_scores) / len(sub_scores)) if sub_scores else 20
