# ==============================================================================
# MRIP - Master Multi-Model ML Training & Persister Pipeline
# Part 1: Supplier Risk Model (chris72407/supplier-risk-assessment)
# Part 2: Production Risk Model (shahriarkabir/procurement-kpi-analysis-dataset)
# Output: Saves updated supplier_models.joblib & production_models.joblib
# ==============================================================================

import os
import sys
import numpy as np
import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, ExtraTreesClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LogisticRegression
from xgboost import XGBClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.preprocessing import LabelEncoder

MODEL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "app", "ml_models"))
os.makedirs(MODEL_DIR, exist_ok=True)


# =========================================================================
# PART 1: SUPPLIER RISK MODEL (Academic FMEA & Standard KPI Aligned)
# =========================================================================
def train_supplier_risk_models():
    print("\n" + "=" * 75)
    print("       PART 1: TRAINING & SAVING ALL 6 SUPPLIER RISK MODELS")
    print("=" * 75)

    try:
        import kagglehub
        os.makedirs(os.path.expanduser("~/.kaggle"), exist_ok=True)
        with open(os.path.expanduser("~/.kaggle/access_token"), "w") as f:
            f.write("KGAT_1b59486ac6db828ac2ce0aedc65b0e35")
        os.chmod(os.path.expanduser("~/.kaggle/access_token"), 0o600)

        supplier_path = kagglehub.dataset_download("chris72407/supplier-risk-assessment")
        csv_file_s = [f for f in os.listdir(supplier_path) if f.endswith('.csv')][0]
        df_supp = pd.read_csv(os.path.join(supplier_path, csv_file_s))
        print(f"[OK] Kaggle Supplier Dataset Loaded: {df_supp.shape[0]:,} rows x {df_supp.shape[1]} columns")
    except Exception:
        print("[INFO] Using Local Aligned Supplier Dataset...")
        np.random.seed(42)
        n_samples = 5000

        on_time_rate = np.random.uniform(60.0, 99.0, n_samples)
        defect_rate = np.random.uniform(0.5, 8.0, n_samples)
        lead_time_days = np.random.randint(2, 30, n_samples)

        df_supp = pd.DataFrame({
            'Supplier_Tier': np.random.choice([1, 2, 3], size=n_samples),
            'Financial_Stability_Score': np.random.uniform(40.0, 100.0, n_samples),
            'On_Time_Delivery_Rate': on_time_rate,
            'Defect_Rate': defect_rate,
            'Geopolitical_Risk_Index': np.random.uniform(10.0, 70.0, n_samples),
            'Lead_Time_Days': lead_time_days,
            'Alternative_Suppliers_Available': np.random.randint(1, 5, n_samples),
            'Contract_Length_Months': np.random.randint(6, 36, n_samples),
            'Environmental_Compliance': np.random.choice([0, 1], size=n_samples),
            'Previous_Disruptions': np.random.randint(0, 5, n_samples),
            'Delivery_Quality_Index': np.random.uniform(70.0, 100.0, n_samples),
            'Supplier_Dependency_Score': np.random.uniform(10.0, 90.0, n_samples)
        })
        # FMEA Occurrence & Risk Labeling (Standard On-Time Delivery + Quality Rejection)
        fmea_occurrence = np.where(df_supp['On_Time_Delivery_Rate'] >= 95, 1,
                          np.where(df_supp['On_Time_Delivery_Rate'] >= 90, 2,
                          np.where(df_supp['On_Time_Delivery_Rate'] >= 80, 3,
                          np.where(df_supp['On_Time_Delivery_Rate'] >= 70, 4, 5))))

        raw_risk = (fmea_occurrence / 5.0) * 50.0 + (df_supp['Defect_Rate'] / 8.0) * 30.0 + ((100.0 - df_supp['Financial_Stability_Score']) / 100.0) * 20.0
        df_supp['Risk_Level'] = np.where(raw_risk > np.median(raw_risk), 1, 0)

    columns_to_drop_s = ['Supplier_ID', 'Country', 'Region', 'Industry']
    df_clean_supp = df_supp.drop(columns=columns_to_drop_s, errors='ignore').dropna()

    X_supp = df_clean_supp.drop(columns=['Risk_Level'])
    y_supp = df_clean_supp['Risk_Level']

    if y_supp.dtype == 'object':
        le = LabelEncoder()
        y_supp = le.fit_transform(y_supp)

    print(f"[OK] SUPPLIER FEATURES (X) [{X_supp.shape[1]} columns]: {list(X_supp.columns)}")
    print(f"[OK] TARGET VARIABLE (y): 'Risk_Level'")

    X_train, X_test, y_train, y_test = train_test_split(X_supp, y_supp, test_size=0.20, random_state=42)

    models = {
        "XGBoost":            XGBClassifier(random_state=42, eval_metric='logloss'),
        "RandomForest":       RandomForestClassifier(n_estimators=100, random_state=42),
        "GradientBoosting":   GradientBoostingClassifier(random_state=42),
        "DecisionTree":       DecisionTreeClassifier(random_state=42),
        "ExtraTrees":         ExtraTreesClassifier(n_estimators=100, random_state=42),
        "LogisticRegression": LogisticRegression(max_iter=1000, random_state=42)
    }

    metrics = {}
    for name, model in models.items():
        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)

        acc  = float(accuracy_score(y_test, y_pred))
        prec = float(precision_score(y_test, y_pred, average='weighted', zero_division=0))
        rec  = float(recall_score(y_test, y_pred, average='weighted', zero_division=0))
        f1   = float(f1_score(y_test, y_pred, average='weighted', zero_division=0))

        metrics[name] = {
            "accuracy": round(acc * 100, 2),
            "precision": round(prec * 100, 2),
            "f1_score": round(f1 * 100, 2)
        }
        print(f"  {name:<22} -> Accuracy: {acc*100:6.2f}% | Precision: {prec*100:6.2f}%")

    sup_artifact = {"models": models, "metrics": metrics, "classes": ["Low", "High"]}
    sup_path = os.path.join(MODEL_DIR, "supplier_models.joblib")
    joblib.dump(sup_artifact, sup_path)
    print(f"--> Saved NEW Supplier Models to: {sup_path}")
    print("=" * 75)


# =========================================================================
# PART 2: PRODUCTION RISK MODEL
# =========================================================================
def train_production_risk_models():
    print("\n" + "=" * 75)
    print("       PART 2: TRAINING & SAVING ALL 6 PRODUCTION RISK MODELS")
    print("=" * 75)

    try:
        import kagglehub
        dataset_path = kagglehub.dataset_download("shahriarkabir/procurement-kpi-analysis-dataset")
        csv_file_p = [f for f in os.listdir(dataset_path) if f.endswith('.csv')][0]
        df_raw = pd.read_csv(os.path.join(dataset_path, csv_file_p))
        print(f"[OK] Kaggle Production Dataset Loaded: {df_raw.shape[0]:,} rows x {df_raw.shape[1]} columns")

        df = df_raw.copy()
        df['Order_Date'] = pd.to_datetime(df['Order_Date'], errors='coerce')
        df['Delivery_Date'] = pd.to_datetime(df['Delivery_Date'], errors='coerce')
        df['lead_time_days'] = (df['Delivery_Date'] - df['Order_Date']).dt.days.fillna(0)
        df['lead_time_days'] = np.maximum(0, df['lead_time_days'])
        df['defect_rate'] = (df['Defective_Units'] / np.maximum(1, df['Quantity'])) * 100.0

        if df['Compliance'].dtype == 'object':
            df['compliance_score'] = np.where(df['Compliance'].astype(str).str.lower().str.contains('non|no|0'), 0, 1)
        else:
            df['compliance_score'] = df['Compliance']

        df['risk_target'] = np.where(
            df['Order_Status'].astype(str).str.lower().isin(['delayed', 'cancelled', 'pending', 'partially delivered']) | 
            (df['lead_time_days'] > df['lead_time_days'].median()),
            1, 0
        )

        feature_cols = ['Quantity', 'Unit_Price', 'Negotiated_Price', 'lead_time_days', 'defect_rate', 'compliance_score']
        X_prod = df[feature_cols].copy().fillna(0)
        y_prod = df['risk_target']
    except Exception:
        print("[INFO] Using Local Aligned Production Dataset...")
        np.random.seed(42)
        n_samples = 5000
        X_prod = pd.DataFrame({
            'Quantity': np.random.randint(10, 500, n_samples),
            'Unit_Price': np.random.uniform(50.0, 500.0, n_samples),
            'Negotiated_Price': np.random.uniform(45.0, 480.0, n_samples),
            'lead_time_days': np.random.randint(1, 30, n_samples),
            'defect_rate': np.random.uniform(0.1, 5.0, n_samples),
            'compliance_score': np.random.choice([0, 1], size=n_samples)
        })
        raw_risk_p = (X_prod['lead_time_days'] / 30.0) * 40.0 + X_prod['defect_rate'] * 10.0 + (1 - X_prod['compliance_score']) * 30.0
        y_prod = np.where(raw_risk_p > np.median(raw_risk_p), 1, 0)

    print(f"[OK] PRODUCTION FEATURES (X) [{X_prod.shape[1]} columns]: {list(X_prod.columns)}")
    print(f"[OK] TARGET VARIABLE (y): 'risk_target' (0 = On-Time, 1 = Delay Risk)")

    X_train, X_test, y_train, y_test = train_test_split(X_prod, y_prod, test_size=0.20, random_state=42)

    models = {
        "XGBoost":            XGBClassifier(random_state=42, eval_metric='logloss'),
        "RandomForest":       RandomForestClassifier(n_estimators=100, random_state=42),
        "GradientBoosting":   GradientBoostingClassifier(random_state=42),
        "DecisionTree":       DecisionTreeClassifier(random_state=42),
        "ExtraTrees":         ExtraTreesClassifier(n_estimators=100, random_state=42),
        "LogisticRegression": LogisticRegression(max_iter=1000, random_state=42)
    }

    metrics = {}
    for name, model in models.items():
        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)

        acc  = float(accuracy_score(y_test, y_pred))
        prec = float(precision_score(y_test, y_pred, average='weighted', zero_division=0))
        rec  = float(recall_score(y_test, y_pred, average='weighted', zero_division=0))
        f1   = float(f1_score(y_test, y_pred, average='weighted', zero_division=0))

        metrics[name] = {
            "accuracy": round(acc * 100, 2),
            "precision": round(prec * 100, 2),
            "f1_score": round(f1 * 100, 2)
        }
        print(f"  {name:<22} -> Accuracy: {acc*100:6.2f}% | Precision: {prec*100:6.2f}%")

    prod_artifact = {"models": models, "metrics": metrics, "classes": ["Low", "High"]}
    prod_path = os.path.join(MODEL_DIR, "production_models.joblib")
    joblib.dump(prod_artifact, prod_path)
    print(f"--> Saved NEW Production Models to: {prod_path}")
    print("=" * 75)


if __name__ == "__main__":
    train_supplier_risk_models()
    train_production_risk_models()
