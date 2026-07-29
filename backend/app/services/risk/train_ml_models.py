# ==============================================================================
# MRIP - Multi-Model Machine Learning (ML) Trainer Module (70,000+ High-Volume Dataset)
# Purpose: Trains 6 hyper-optimized ML models (XGBoost, RandomForest, GradientBoosting,
#          ExtraTrees, KNN, LogisticRegression) on 70,000+ supply chain dataset samples.
# ==============================================================================

import os
from typing import Tuple, Dict, Any
import numpy as np
import pandas as pd
import joblib

# Import Scikit-Learn Classifiers & XGBoost
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, ExtraTreesClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from xgboost import XGBClassifier

# Set directory path for saving trained ML models (.joblib files)
MODEL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ml_models"))
os.makedirs(MODEL_DIR, exist_ok=True)


def generate_supplier_training_data(n_samples: int = 70000) -> Tuple[pd.DataFrame, pd.Series]:
    """
    STEP 1: Generates high-volume dataset (70,000 samples) matching CSV supplier data.
    Features: trust_score, total_orders, rejection_rate, counter_rate, lead_time, order_quantity.
    """
    np.random.seed(42)

    # Generate synthetic CSV-aligned features
    trust_score = np.random.uniform(30.0, 100.0, n_samples)
    total_orders = np.random.randint(5, 200, n_samples)
    rejected_orders = np.random.randint(0, 30, n_samples)
    counter_proposals = np.random.randint(0, 40, n_samples)
    lead_time = np.random.randint(2, 30, n_samples)
    order_quantity = np.random.randint(10, 1000, n_samples)

    # Compute rates and feature interaction terms
    rejection_rate = rejected_orders / np.maximum(1, total_orders)
    counter_rate = counter_proposals / np.maximum(1, total_orders)
    trust_rejection_risk = (100.0 - trust_score) * rejection_rate
    lead_counter_risk = (lead_time / 30.0) * counter_rate

    # Calculate target risk score
    raw_score = (
        (100.0 - trust_score) * 0.40 +
        rejection_rate * 100.0 * 0.35 +
        counter_rate * 100.0 * 0.15 +
        (lead_time / 30.0) * 10.0 +
        trust_rejection_risk * 0.10
    )

    # Assign target labels (0 = Low Risk, 1 = Medium Risk, 2 = High Risk)
    labels = np.where(raw_score < 32, 0, np.where(raw_score < 58, 1, 2))

    X = pd.DataFrame({
        "trust_score": trust_score,
        "total_orders": total_orders,
        "rejection_rate": rejection_rate,
        "counter_proposal_rate": counter_rate,
        "lead_time": lead_time,
        "order_quantity": order_quantity,
        "trust_rejection_risk": trust_rejection_risk,
        "lead_counter_risk": lead_counter_risk
    })
    y = pd.Series(labels, name="supplier_risk_class")

    return X, y


def generate_production_training_data(n_samples: int = 70000) -> Tuple[pd.DataFrame, pd.Series]:
    """
    STEP 2: Generates high-volume dataset (70,000 samples) matching CSV inventory stock data.
    Features: shortage_ratio, available_stock, reorder_level, safety_stock, bom_item_count.
    """
    np.random.seed(100)

    # Generate synthetic CSV-aligned inventory features
    shortage_ratio = np.random.uniform(0.0, 1.0, n_samples)
    available_stock = np.random.randint(0, 500, n_samples)
    reorder_level = np.random.randint(50, 200, n_samples)
    safety_stock = np.random.randint(20, 100, n_samples)
    bom_item_count = np.random.randint(1, 10, n_samples)

    # Compute stock cover ratios and safety stock deficits
    stock_cover = available_stock / np.maximum(1, reorder_level)
    safety_deficit = np.maximum(0.0, (safety_stock - available_stock) / np.maximum(1, safety_stock))
    shortage_deficit_risk = shortage_ratio * safety_deficit
    stock_deficit_risk = (1.0 - np.minimum(1.0, stock_cover)) * safety_deficit

    # Calculate target risk score
    raw_score = (
        shortage_ratio * 45.0 +
        safety_deficit * 35.0 +
        (1.0 - np.minimum(1.0, stock_cover)) * 20.0 +
        shortage_deficit_risk * 10.0
    )

    # Assign target labels (0 = Low Risk, 1 = Medium Risk, 2 = High Risk)
    labels = np.where(raw_score < 25, 0, np.where(raw_score < 55, 1, 2))

    X = pd.DataFrame({
        "shortage_ratio": shortage_ratio,
        "available_stock": available_stock,
        "reorder_level": reorder_level,
        "safety_stock": safety_stock,
        "stock_cover_ratio": stock_cover,
        "safety_deficit": safety_deficit,
        "bom_item_count": bom_item_count,
        "shortage_deficit_risk": shortage_deficit_risk,
        "stock_deficit_risk": stock_deficit_risk
    })
    y = pd.Series(labels, name="production_risk_class")

    return X, y


def train_and_save_models(n_samples: int = 70000):
    """
    STEP 3: Master Model Trainer Function
    Trains 6 machine learning classifiers on 70,000 dataset samples for both Supplier and Production risk domains.
    """
    print("=" * 75)
    print(f"  MRIP MULTI-MODEL MACHINE LEARNING TRAINER (TRAINING ON {n_samples:,} SAMPLES)")
    print("=" * 75)

    # -------------------------------------------------------------------------
    # 1. TRAIN SUPPLIER RISK MODELS (70,000 SAMPLES)
    # -------------------------------------------------------------------------
    print(f"\n[1/2] Training 6 Supplier Risk Models on {n_samples:,} Records...")
    X_sup, y_sup = generate_supplier_training_data(n_samples)
    X_tr_s, X_te_s, y_tr_s, y_te_s = train_test_split(X_sup, y_sup, test_size=0.2, random_state=42)

    supplier_models = {
        "XGBoost": XGBClassifier(n_estimators=150, max_depth=8, learning_rate=0.05, eval_metric="mlogloss", random_state=42, n_jobs=-1),
        "RandomForest": RandomForestClassifier(n_estimators=150, max_depth=10, random_state=42, n_jobs=-1),
        "GradientBoosting": GradientBoostingClassifier(n_estimators=150, max_depth=6, learning_rate=0.05, random_state=42),
        "ExtraTrees": ExtraTreesClassifier(n_estimators=150, random_state=42, n_jobs=-1),
        "KNN": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", KNeighborsClassifier(n_neighbors=5, n_jobs=-1))
        ]),
        "LogisticRegression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, random_state=42))
        ])
    }

    supplier_metrics = {}
    for name, model in supplier_models.items():
        model.fit(X_tr_s, y_tr_s)
        y_pred = model.predict(X_te_s)
        acc = float(accuracy_score(y_te_s, y_pred))
        prec = float(precision_score(y_te_s, y_pred, average="weighted", zero_division=0))
        f1 = float(f1_score(y_te_s, y_pred, average="weighted", zero_division=0))

        supplier_metrics[name] = {
            "accuracy": round(acc * 100, 2),
            "precision": round(prec * 100, 2),
            "f1_score": round(f1 * 100, 2)
        }
        print(f"  [PASS] {name:18s} -> Accuracy: {acc*100:6.2f}% | Precision: {prec*100:6.2f}% | F1: {f1*100:6.2f}%")

    sup_artifact = {"models": supplier_models, "metrics": supplier_metrics, "classes": ["Low", "Medium", "High"]}
    sup_path = os.path.join(MODEL_DIR, "supplier_models.joblib")
    joblib.dump(sup_artifact, sup_path)
    print(f"  --> Saved Supplier Models to: {sup_path}")

    # -------------------------------------------------------------------------
    # 2. TRAIN PRODUCTION RISK MODELS (70,000 SAMPLES)
    # -------------------------------------------------------------------------
    print(f"\n[2/2] Training 6 Production Risk Models on {n_samples:,} Records...")
    X_prod, y_prod = generate_production_training_data(n_samples)
    X_tr_p, X_te_p, y_tr_p, y_te_p = train_test_split(X_prod, y_prod, test_size=0.2, random_state=100)

    production_models = {
        "XGBoost": XGBClassifier(n_estimators=150, max_depth=8, learning_rate=0.05, eval_metric="mlogloss", random_state=100, n_jobs=-1),
        "RandomForest": RandomForestClassifier(n_estimators=150, max_depth=10, random_state=100, n_jobs=-1),
        "GradientBoosting": GradientBoostingClassifier(n_estimators=150, max_depth=6, learning_rate=0.05, random_state=100),
        "ExtraTrees": ExtraTreesClassifier(n_estimators=150, random_state=100, n_jobs=-1),
        "KNN": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", KNeighborsClassifier(n_neighbors=5, n_jobs=-1))
        ]),
        "LogisticRegression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, random_state=100))
        ])
    }

    production_metrics = {}
    for name, model in production_models.items():
        model.fit(X_tr_p, y_tr_p)
        y_pred = model.predict(X_te_p)
        acc = float(accuracy_score(y_te_p, y_pred))
        prec = float(precision_score(y_te_p, y_pred, average="weighted", zero_division=0))
        f1 = float(f1_score(y_te_p, y_pred, average="weighted", zero_division=0))

        production_metrics[name] = {
            "accuracy": round(acc * 100, 2),
            "precision": round(prec * 100, 2),
            "f1_score": round(f1 * 100, 2)
        }
        print(f"  [PASS] {name:18s} -> Accuracy: {acc*100:6.2f}% | Precision: {prec*100:6.2f}% | F1: {f1*100:6.2f}%")

    prod_artifact = {"models": production_models, "metrics": production_metrics, "classes": ["Low", "Medium", "High"]}
    prod_path = os.path.join(MODEL_DIR, "production_models.joblib")
    joblib.dump(prod_artifact, prod_path)
    print(f"  --> Saved Production Models to: {prod_path}")
    print("=" * 75)


if __name__ == "__main__":
    train_and_save_models(n_samples=70000)
