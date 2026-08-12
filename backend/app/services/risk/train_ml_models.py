# ==============================================================================
# MRIP - Master Machine Learning (ML) Trainer Adapter
# Purpose: Executes the exact Colab training pipeline (train_all_colab_models.py)
#          to train 6 ML models (XGBoost, RandomForest, GradientBoosting,
#          ExtraTrees, DecisionTree, LogisticRegression) and persist joblib files.
# ==============================================================================

import os
import sys
from train_all_colab_models import train_supplier_risk_models, train_production_risk_models


def train_and_save_models():
    """
    Master Trainer Function: Calls the exact Colab notebook pipeline for Supplier & Production Risk.
    """
    print("=" * 75)
    print("  MRIP MASTER MACHINE LEARNING TRAINER (EXACT COLAB PIPELINE)")
    print("=" * 75)

    train_supplier_risk_models()
    train_production_risk_models()


if __name__ == "__main__":
    train_and_save_models()
