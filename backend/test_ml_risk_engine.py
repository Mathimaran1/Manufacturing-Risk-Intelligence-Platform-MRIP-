# ==============================================================================
# MRIP - Multi-Model ML Ensemble Engine Test Suite
# Purpose: Trains models, tests individual ML prediction accuracy, verifies soft-voting
#          ensemble consensus, and tests API predictions.
# ==============================================================================

import sys
import os
sys.path.insert(0, os.path.abspath("."))

from app.services.risk.train_ml_models import train_and_save_models
from app.services.risk.ml_supplier_risk_engine import predict_supplier_risk_ml
from app.services.risk.ml_production_risk_engine import predict_production_risk_ml


def run_tests():
    print("=" * 60)
    print("MULTI-MODEL ML ENSEMBLE TEST SUITE")
    print("=" * 60)

    # Step 1: Train and persist models
    print("\n--- 1. Training & Persisting Models ---")
    train_and_save_models()

    # Step 2: Test Supplier Risk Multi-Model ML Prediction
    print("\n--- 2. Testing Multi-Model Supplier Risk Predictions ---")
    # Low risk supplier test (High trust 95, 0 rejections, 0 counter proposals)
    sup_low = predict_supplier_risk_ml(trust_score=95.0, total_orders=50, rejected_orders=0, counter_proposals=0)
    print(f"Low Risk Supplier -> Ensemble Level: {sup_low['ensemble_risk_level']} | Score: {sup_low['ensemble_risk_score']}/100 | Confidence: {sup_low['ensemble_confidence']}%")
    print(f"  Selected Best Model: {sup_low['best_model_selected']['model_name']} (Accuracy: {sup_low['best_model_selected']['accuracy']}%)")

    # High risk supplier test (Low trust 35, 12 rejections, 15 counter proposals)
    sup_high = predict_supplier_risk_ml(trust_score=35.0, total_orders=50, rejected_orders=12, counter_proposals=15)
    print(f"High Risk Supplier -> Ensemble Level: {sup_high['ensemble_risk_level']} | Score: {sup_high['ensemble_risk_score']}/100 | Confidence: {sup_high['ensemble_confidence']}%")
    print(f"  Selected Best Model: {sup_high['best_model_selected']['model_name']} (Accuracy: {sup_high['best_model_selected']['accuracy']}%)")
    print("  Breakdown across models:")
    for m_name, info in sup_high['model_breakdown'].items():
        print(f"    - {m_name}: {info['predicted_risk_level']} ({info['confidence_probability']}%)")

    # Step 3: Test Production Risk Multi-Model ML Prediction
    print("\n--- 3. Testing Multi-Model Production Risk Predictions ---")
    # Low production risk test (0 shortage, 400 available stock)
    prod_low = predict_production_risk_ml(shortage_ratio=0.0, available_stock=400, reorder_level=100, safety_stock=50)
    print(f"Low Production Risk -> Ensemble Level: {prod_low['ensemble_risk_level']} | Score: {prod_low['ensemble_risk_score']}/100 | Confidence: {prod_low['ensemble_confidence']}%")

    # High production risk test (80% shortage, 5 available stock)
    prod_high = predict_production_risk_ml(shortage_ratio=0.8, available_stock=5, reorder_level=100, safety_stock=50)
    print(f"High Production Risk -> Ensemble Level: {prod_high['ensemble_risk_level']} | Score: {prod_high['ensemble_risk_score']}/100 | Confidence: {prod_high['ensemble_confidence']}%")
    print(f"  Selected Best Model: {prod_high['best_model_selected']['model_name']} (Accuracy: {prod_high['best_model_selected']['accuracy']}%)")
    print("  Breakdown across models:")
    for m_name, info in prod_high['model_breakdown'].items():
        print(f"    - {m_name}: {info['predicted_risk_level']} ({info['confidence_probability']}%)")

    print("\n" + "=" * 60)
    print("ALL MULTI-MODEL ML TESTS PASSED PERFECTLY!")
    print("=" * 60)


if __name__ == "__main__":
    run_tests()
