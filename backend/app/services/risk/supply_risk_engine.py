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



def calculate_fmea_rpn_supplier(
    delay_days: int,
    po_status: str,
    trust_score: float,
    alt_suppliers_count: int = 2
) -> float:
    """
    Academic FMEA RPN Supplier Risk Engine:
    - Occurrence (O): Derived from Delay Days (1 to 5)
    - Severity (S): Derived from Production Impact Consequence (1 to 5)
    - Detection (D): Derived from Trust Score & Alternative Vendor Availability (1 to 5)
    - RPN = S * O * D  (Normalized to 0-100%)
    """
    # 1. Occurrence (O) - Measured by Delay Days
    if delay_days <= 0:
        O = 1
    elif delay_days <= 2:
        O = 2
    elif delay_days <= 5:
        O = 3
    elif delay_days <= 10:
        O = 4
    else:
        O = 5

    # 2. Severity (S) - Measured by Consequence on Production Assembly
    status_lower = po_status.lower() if po_status else ""
    if "rejected" in status_lower:
        S = 5  # Production stoppage / critical order failure
    elif "machine" in status_lower or "breakdown" in status_lower:
        S = 4  # Major production interruption
    elif "counter" in status_lower:
        S = 3  # Moderate production delay
    elif "pending" in status_lower:
        S = 2  # Minor scheduling adjustment
    else:
        S = 1  # No production impact

    # 3. Detection (D) - Measured by Vendor Reliability & Alternative Supplier Redundancy
    if trust_score >= 85.0 and alt_suppliers_count >= 2:
        D = 1  # High early detection / backup available
    elif trust_score >= 75.0 and alt_suppliers_count >= 1:
        D = 2  # Good detection
    elif trust_score >= 65.0:
        D = 3  # Moderate detection
    elif trust_score >= 50.0:
        D = 4  # Difficult detection
    else:
        D = 5  # Hidden disruption risk / single-source dependency

    rpn = S * O * D  # Max = 125
    rpn_score_pct = (rpn / 125.0) * 100.0
    return rpn_score_pct


def calculate_supplier_performance_score(
    trust_score: float,
    total_orders: int,
    completed_orders: int,
    rejected_orders: int,
    supplier_status: str = "Active"
) -> float:
    """
    Industrial Supplier Performance Scorecard Engine (Independent KPIs):
    - OTD Rate (40%): On-time delivery punctuality KPI
    - Quality Score (35%): 100% - Rejection Rate (%)
    - Reliability Score (15%): Independent Historical Fulfillment Rate (completed / total)
    - Compliance Score (10%): Contract & status compliance (100% if Active, else 0%)
    """
    otd_rate = max(10.0, min(100.0, trust_score))
    rejection_rate = (float(rejected_orders) / float(max(1, total_orders))) * 100.0
    quality_score = max(0.0, 100.0 - rejection_rate)
    
    # Independent Reliability KPI: Ratio of successfully completed orders
    reliability_score = (float(completed_orders) / float(max(1, total_orders))) * 100.0 if total_orders > 0 else float(trust_score)
    compliance_score = 100.0 if str(supplier_status).lower() == "active" else 0.0

    perf_score = (
        (0.40 * otd_rate) +
        (0.35 * quality_score) +
        (0.15 * reliability_score) +
        (0.10 * compliance_score)
    )
    return round(perf_score, 2)


def calculate_supply_risk(pos: List[PurchaseOrder], db: Session, has_shortage: bool = True) -> int:
    """
    Calculates Hybrid B1 Supply Risk (0 to 100):
    - Rule-based evaluation using FMEA RPN (Severity * Occurrence * Detection) + Trust Risk derived from Supplier Performance Score.
    - Multi-Model ML Ensemble prediction (XGBoost, RandomForest, GradientBoosting, ExtraTrees, DecisionTree, LogisticReg).
    - Blends Rule & ML predictions for max precision.
    """
    if not pos:
        # No purchase orders issued at all is only safe when nothing is actually
        # needed (no BOM shortage) — e.g. warehouse stock already covers the order.
        # If there IS a real shortage and zero procurement action has been taken,
        # that is itself a high-risk state, not a low-risk default.
        return 90 if has_shortage else 5

    sub_scores = []
    for po in pos:
        sup = db.scalar(select(Supplier).where(Supplier.supplier_id == po.supplier_id))
        trust_score = sup.trust_score if sup else 100.0
        total_orders = sup.total_orders if sup else 10
        rejected_orders = sup.rejected_orders if sup else 0
        completed_orders = sup.completed_orders if sup else (total_orders - rejected_orders)
        counter_proposals = sup.counter_proposals if sup else 0
        sup_status = sup.status if sup else "Active"

        # 1. Compute Supplier Performance Score & Derived Trust Risk
        perf_score = calculate_supplier_performance_score(trust_score, total_orders, completed_orders, rejected_orders, sup_status)
        trust_risk = max(0.0, 100.0 - perf_score)

        # Calculate delay days for PO
        delay_days = 0
        if po.proposed_delivery_date and po.expected_delivery_date and po.proposed_delivery_date > po.expected_delivery_date:
            delay_days = (po.proposed_delivery_date - po.expected_delivery_date).days

        # 2. Academic FMEA RPN Risk Score
        rpn_score_pct = calculate_fmea_rpn_supplier(delay_days, po.status, trust_score)

        heuristic_risk = min(100, int((0.70 * rpn_score_pct) + (0.30 * trust_risk)))

        # 3. Multi-Model ML Ensemble Prediction Score
        ml_result = predict_supplier_risk_ml(
            trust_score=trust_score,
            total_orders=total_orders,
            rejected_orders=rejected_orders,
            counter_proposals=counter_proposals
        )
        ml_score = ml_result["ensemble_risk_score"]

        # Hybrid blend (50% Heuristic FMEA RPN + 50% ML Ensemble Consensus)
        hybrid_risk = int(min(100, max(0, 0.5 * heuristic_risk + 0.5 * ml_score)))
        sub_scores.append(hybrid_risk)

    return int(sum(sub_scores) / len(sub_scores)) if sub_scores else 20

