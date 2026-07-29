# ==============================================================================
# MRIP - B2/B3 Production Risk Analysis Engine (Hybrid Rule & ML Ensemble)
# Purpose: Evaluates inventory allocation, safety stock buffers, material shortages,
#          and combines them with 4 Multi-Model ML Ensemble predictions.
# ==============================================================================

from typing import List, Dict, Any
from app.services.risk.ml_production_risk_engine import predict_production_risk_ml


def calculate_production_risk(materials_graph: List[Dict[str, Any]]) -> int:
    """
    Calculates Hybrid B2/B3 Production Risk (0 to 100):
    - Rule-based evaluation (shortage ratio across product BOM).
    - Multi-Model ML Ensemble prediction (RandomForest, GradientBoosting, LogisticReg, ExtraTrees).
    - Blends Rule & ML predictions for max precision.
    """
    if not materials_graph:
        return 0

    shortage_count = 0
    total_mats = len(materials_graph)
    total_shortage = 0
    total_needed = 0
    available_stock_sum = 0

    for m in materials_graph:
        shortage = m.get("shortage", 0)
        needed = m.get("total_quantity_needed", 1)
        avail = m.get("available_stock", 0)

        total_shortage += shortage
        total_needed += needed
        available_stock_sum += avail

        if shortage > 0:
            shortage_count += 1

    if total_mats == 0:
        return 0

    # 1. Rule-Based Heuristic Risk
    heuristic_risk = int((shortage_count / total_mats) * 100)

    # 2. Multi-Model ML Ensemble Prediction
    shortage_ratio = float(total_shortage) / float(max(1, total_needed))
    avg_available = available_stock_sum // max(1, total_mats)

    ml_result = predict_production_risk_ml(
        shortage_ratio=shortage_ratio,
        available_stock=avg_available,
        bom_item_count=total_mats
    )
    ml_score = ml_result["ensemble_risk_score"]

    # Hybrid blend (50% Heuristic Rule + 50% ML Ensemble Consensus)
    hybrid_risk = int(min(100, max(0, 0.5 * heuristic_risk + 0.5 * ml_score)))
    return hybrid_risk
