# Risk Calculation Formulas — MRIP

Reference for every formula, weight, threshold, and ML model used to compute risk in this codebase. All file paths are relative to `backend/`.

## Contents

1. [Overview: risk pipeline](#1-overview-risk-pipeline)
2. [B1 — Supply Risk](#2-b1--supply-risk)
3. [B2/B3 — Production Risk](#3-b2b3--production-risk)
4. [B4 — Business Impact](#4-b4--business-impact)
5. [B5 — Overall / Unified Risk Score](#5-b5--overall--unified-risk-score)
6. [Root Cause & Delay-Day Calculation](#6-root-cause--delay-day-calculation)
7. [ML Ensemble Models](#7-ml-ensemble-models)
8. [Groq LLM Usage](#8-groq-llm-usage)
9. [Quick-reference tables](#9-quick-reference-tables)

---

## 1. Overview: risk pipeline

`app/services/risk/risk_engine.py` (`evaluate_order_risk`) orchestrates everything, in this order:

```
Sales Order
   │
   ├─► build_supply_chain_graph()           (root_cause_graph_engine.py)
   │      → materials graph: shortage, lead_time, reserved_stock, PO coverage
   │
   ├─► analyze_root_cause(graph)            (root_cause_graph_engine.py)
   │      → delay_days, root_cause text, has_bottleneck
   │
   ├─► calculate_supply_risk(POs)           (supply_risk_engine.py)      ──┐
   ├─► calculate_production_risk(materials) (production_risk_engine.py) ──┤ inputs to
   ├─► calculate_business_impact(...)       (business_impact_engine.py) ──┘ overall score
   │
   └─► overall_score = 0.4·Supply + 0.3·Production + 0.3·BusinessImpact
          → risk_level classification (Low/Medium/High/Critical)
          → AI recommendation (Groq) + notification if High/Critical
```

Each of the three sub-scores (Supply, Production, Business Impact) is itself a blend of **rule-based heuristics** (FMEA-style / weighted-scorecard) and, for Supply and Production, a **6-model ML ensemble**.

---

## 2. B1 — Supply Risk

Source: `app/services/risk/supply_risk_engine.py`

### 2.1 FMEA Risk Priority Number (RPN) — per Purchase Order

Classic FMEA formula:

```
RPN = Severity (S) × Occurrence (O) × Detection (D)         # range 1–125
RPN_score_% = (RPN / 125) × 100
```

**Occurrence (O)** — from delay days:

| delay_days | O |
|---|---|
| ≤ 0 | 1 |
| ≤ 2 | 2 |
| ≤ 5 | 3 |
| ≤ 10 | 4 |
| > 10 | 5 |

**Severity (S)** — from PO status keyword:

| status contains | S |
|---|---|
| "rejected" | 5 |
| "machine" / "breakdown" | 4 |
| "counter" | 3 |
| "pending" | 2 |
| else | 1 |

**Detection (D)** — from supplier trust score & alternate-supplier count:

| condition | D |
|---|---|
| trust ≥ 85 and alt suppliers ≥ 2 | 1 |
| trust ≥ 75 and alt suppliers ≥ 1 | 2 |
| trust ≥ 65 | 3 |
| trust ≥ 50 | 4 |
| else | 5 |

### 2.2 Supplier Performance Scorecard

```
OTD_rate          = clamp(trust_score, 10, 100)
rejection_rate    = (rejected_orders / total_orders) × 100
quality_score     = 100 − rejection_rate
reliability_score = (completed_orders / total_orders) × 100        (or trust_score if no orders)
compliance_score  = 100 if supplier_status == "Active" else 0

performance_score = 0.40·OTD_rate + 0.35·quality_score + 0.15·reliability_score + 0.10·compliance_score
```

**Weights: On-Time-Delivery 40% · Quality 35% · Reliability 15% · Compliance 10%**

### 2.3 Per-PO Supply Risk

```
trust_risk      = 100 − performance_score
heuristic_risk  = 0.70 × RPN_score_% + 0.30 × trust_risk

ml_score        = predict_supplier_risk_ml(...).ensemble_risk_score      (see §7)

hybrid_risk     = clamp(0.5 × heuristic_risk + 0.5 × ml_score, 0, 100)
```

**Weights: RPN 70% / trust 30% for the heuristic; then heuristic 50% / ML 50% for the hybrid blend.**

### 2.4 Order-level Supply Risk

```
supply_risk = average(hybrid_risk across all POs on the order)
```

If the order has zero POs, supply risk defaults to a flat **10**.

`risk_engine.py` applies a floor afterward: if any PO is Counter-Proposed/Accepted *and* (notes mention "machine" *or* delivery is late), `supply_risk = max(75, supply_risk)`.

---

## 3. B2/B3 — Production Risk

Source: `app/services/risk/production_risk_engine.py`

### 3.1 Rule-based heuristic

Over all BOM materials on the order:

```
heuristic_risk = (materials_with_shortage / total_materials) × 100
```

### 3.2 ML input features

```
shortage_ratio = total_shortage / total_needed
avg_available  = total_available_stock // total_materials     (integer division)
```
→ fed into `predict_production_risk_ml(...)` (see §7) → `ml_score`.

### 3.3 Hybrid blend

```
hybrid_risk = clamp(0.5 × heuristic_risk + 0.5 × ml_score, 0, 100)
```

Returns 0 if there are no materials at all.

`risk_engine.py` floor: if there's a counter-proposal or the root-cause analysis found a bottleneck, `production_risk = max(65, production_risk)`.

---

## 4. B4 — Business Impact

Source: `app/services/risk/business_impact_engine.py`

### 4.1 On-time / no bottleneck

```
impact_score     = 10
revenue_at_risk  = $0.00
```

### 4.2 Delayed / bottleneck present

```
revenue_at_risk = order_value

business_impact_score = clamp( (revenue_at_risk / 10000) × 100, 10, 100 )
```

Min-max normalization of dollar exposure onto a 0–100 scale, using a fixed **$10,000 cap**. (An FMEA-style Occurrence bucket and a severity flag — `4` if order_value ≥ $5,000 else `3` — are also computed here but are used only in the LLM narrative, not in the numeric score.)

### 4.3 Financial explanation text (Groq)

A one-sentence, human-readable explanation of the $ at risk is generated via Groq (`generate_llm_transparent_explanation`) — see §8. If the LLM is unavailable, a deterministic fallback string is used instead. This text is **presentational only** and does not feed back into `business_impact_score`.

---

## 5. B5 — Overall / Unified Risk Score

Source: `app/services/risk/risk_engine.py::evaluate_order_risk`

```
overall_score = round( 0.4 × supply_risk + 0.3 × production_risk + 0.3 × business_impact_score )
```

**Weights: Supply 40% · Production 30% · Business Impact 30%**

### Risk-level classification

```
if overall_score >= 85:                          "Critical"
elif overall_score >= 75 OR has_counter_proposal: "High"
elif overall_score >= 50:                         "Medium"
else:                                              "Low"

# Delay-severity floor — applied after the above, never downgrades:
if delay_days > 10:  level = max(level, "High")    # Critical-severity delay (FMEA Occurrence 5)
elif delay_days >= 6: level = max(level, "Medium")  # Severe-severity delay (FMEA Occurrence 4)
```

Notes:
- A counter-proposal on any PO forces the order to at least **"High"**, regardless of numeric score.
- A delay of 6–10 days (Severe on the FMEA Occurrence scale) forces at least **"Medium"**; a delay of more than 10 days (Critical) forces at least **"High"** — even when the composite score itself is Low, since a healthy supply/production picture can otherwise mask a genuinely severe delivery delay. This only ever raises the level the numeric score already earned, never lowers it. Same severity buckets the delay tag on the ML Risk & Finance page uses.

### Downstream effects

- `risk_level ∈ {High, Critical}` → a `Notification` record is created.
- An AI recommendation (Groq, or deterministic fallback keyed off the same 85/75 thresholds) is generated and stored alongside the assessment.
- Net profit bookkeeping (informational, not a risk input):
  ```
  procurement_cost = Σ (PO item total_price) over non-Rejected PO items
  projected_profit = revenue_at_risk − procurement_cost
  ```

---

## 6. Root Cause & Delay-Day Calculation

Source: `app/services/risk/root_cause_graph_engine.py`

### 6.1 Shortage (per BOM material)

```
total_needed    = bom.quantity_required × sales_order.order_quantity
po_covered_qty  = Σ quantity on PurchaseOrderItems whose PO.status != "Rejected"
shortage        = max(0, total_needed − (reserved_stock + po_covered_qty))
```

This is the **canonical** shortage formula — it deliberately credits stock already on order via non-rejected POs, replacing an earlier version that double-counted shortages.

### 6.2 Delay days, by root-cause case

| Case | Formula |
|---|---|
| No PO issued at all | `delay = supplier_lead_time` (default 7 days) |
| PO Counter-Proposed / Accepted / Pending, and proposed date is later than expected | `delay = max(3, (proposed_delivery_date − expected_delivery_date).days)` |
| Same, but dates missing and notes mention "machine"/"extra" | `delay = max(3, 5)` = 5 |
| PO Rejected | `delay = supplier_lead_time + 3` |

The order's overall `delay_days` = **max delay across all root causes found** (i.e. the worst bottleneck material drives the order-level delay). If no shortages exist, `delay_days = 0` and root cause is reported as "Optimal Supply Chain Flow."

---

## 7. ML Ensemble Models

Sources: `app/services/risk/ml_production_risk_engine.py`, `ml_supplier_risk_engine.py`, trained by `backend/train_all_colab_models.py`.

### 7.1 Models (6 per domain, identical algorithm set for Production and Supplier)

| Model | Config |
|---|---|
| XGBoost | `XGBClassifier(random_state=42, eval_metric='logloss')` |
| Random Forest | `RandomForestClassifier(n_estimators=100, random_state=42)` |
| Gradient Boosting | `GradientBoostingClassifier(random_state=42)` |
| Decision Tree | `DecisionTreeClassifier(random_state=42)` |
| Extra Trees | `ExtraTreesClassifier(n_estimators=100, random_state=42)` |
| Logistic Regression | `LogisticRegression(max_iter=1000, random_state=42)` |

Trained on an 80/20 split (`test_size=0.20, random_state=42`), 2 output classes: `["Low", "High"]`. Metrics (accuracy, weighted precision/recall/F1) are stored per model in the joblib artifact and surfaced in API responses as `model_breakdown`.

### 7.2 Production risk features (per prediction)

```
Quantity          = available_stock  (or 100 if ≤0)
Unit_Price        = 150.0                     # constant
Negotiated_Price  = 140.0                     # constant
lead_time_days    = int(shortage_ratio × 15)
defect_rate       = shortage_ratio × 2.0
compliance_score  = 1 if shortage_ratio < 0.5 else 0
```

Training labels (when the live Kaggle procurement dataset is available):
```
risk_target = 1  if  order_status ∈ {delayed, cancelled, pending, partially delivered}
                 OR  lead_time_days > median(lead_time_days)
              else 0
```

### 7.3 Supplier risk features (per prediction)

```
Supplier_Tier                   = 1 if trust>80, 2 if trust>60, else 3
Financial_Stability_Score       = trust_score
On_Time_Delivery_Rate           = max(10, 100 − rejection_rate×100)
Defect_Rate                     = rejection_rate × 10
Geopolitical_Risk_Index         = 20.0                     # constant
Lead_Time_Days                  = lead_time
Alternative_Suppliers_Available = 2                        # constant
Contract_Length_Months          = 12                       # constant
Environmental_Compliance        = 1 if trust_score>50 else 0
Previous_Disruptions            = rejected_orders
Delivery_Quality_Index          = trust_score
Supplier_Dependency_Score       = counter_rate × 100
```

Fallback synthetic training-label formula (used when the Kaggle dataset isn't available):
```
fmea_occurrence = 1 (OTD≥95) … 5 (OTD<70)
raw_risk = (fmea_occurrence/5)×50 + (defect_rate/8)×30 + ((100−financial_stability)/100)×20
label = "High" if raw_risk > median(raw_risk) else "Low"
```

### 7.4 Soft-voting ensemble (both domains, identical logic)

```
ensemble_probs      = mean(predict_proba across the 6 models)
ensemble_class      = argmax(ensemble_probs)
ensemble_confidence = ensemble_probs[ensemble_class]

# risk score mapped from class probability (2-class case: Low, High)
ml_risk_score = ensemble_probs[Low] × 10 + ensemble_probs[High] × 85
```

"Low" anchors the score near 10, "High" anchors it near 85 — the ensemble score is a probability-weighted blend between those anchors, not a raw probability. The individual model with the single highest class confidence is separately reported as `best_model_selected` (for display; it does not have to agree with the ensemble class).

---

## 8. Groq LLM Usage

Source: `app/services/risk/groq_llm_adapter.py`, consumed by `business_impact_engine.py`, `risk_engine.py`, `root_cause_graph_engine.py`, `llm_assistant_engine.py`.

The LLM **never computes a numeric score** — every score above is pure Python/SQL/ML math. Groq is used only to turn already-computed numbers into a natural-language sentence, with a deterministic template as fallback whenever the API key is missing, the call fails, or the response is too short:

| Caller | Purpose | Falls back to |
|---|---|---|
| `root_cause_graph_engine.summarize_bottleneck_with_ai` | 1-sentence explanation of the delay's root cause | `summarize_bottleneck_clean` (f-string template) |
| `business_impact_engine.generate_llm_transparent_explanation` | 1-sentence $-at-risk explanation | `"${order_value:,.2f} ... due to a {delay_days}-day supply chain delay."` |
| `risk_engine.generate_ai_recommendation` | 1–2 sentence action plan for the plant manager | Score-threshold templates (≥85 Critical / ≥75 High / else Moderate) |
| `llm_assistant_engine.llm_answer_question` | Conversational Q&A over KPIs / order detail | Extensive keyword-matched static text blocks |

Call parameters: `temperature=0.6`, `max_completion_tokens=2048`, `top_p=0.95`, model = `settings.GROQ_MODEL` (default `deepseek-r1-distill-qwen-32b`). Responses are cached in DuckDB (MD5 hash of `system_prompt + user_prompt`) for instant reuse on identical prompts.

`llm_assistant_engine.py`'s "universal" chatbot mode builds its system prompt entirely from live queries (`_build_universal_context`) — order counts, revenue totals, top suppliers' real trust scores, low-stock materials, all computed fresh per request, with no hardcoded margin/accuracy/order-count values baked into the prompt. (An earlier draft of this doc flagged hardcoded demo values here; that's since been cleaned up — verify against the current source if in doubt.)

---

## 9. Quick-reference tables

### 9.1 All weights & constants

| Formula | Weights / Constants | Source |
|---|---|---|
| Production Risk hybrid | 0.5·heuristic + 0.5·ML | `production_risk_engine.py` |
| Supply Risk heuristic (per PO) | 0.70·RPN% + 0.30·trust_risk | `supply_risk_engine.py` |
| Supply Risk hybrid (per PO) | 0.5·heuristic + 0.5·ML | `supply_risk_engine.py` |
| Supplier Performance Score | 0.40·OTD + 0.35·Quality + 0.15·Reliability + 0.10·Compliance | `supply_risk_engine.py` |
| FMEA RPN | S × O × D, normalized ÷125 × 100 | `supply_risk_engine.py` |
| Overall Risk Score (B5) | 0.4·Supply + 0.3·Production + 0.3·BusinessImpact | `risk_engine.py` |
| Business Impact score | clamp((revenue_at_risk / 10000) × 100, 10, 100) | `business_impact_engine.py` |
| ML ensemble risk score (2-class) | probs[Low]×10 + probs[High]×85 | `ml_production_risk_engine.py`, `ml_supplier_risk_engine.py` |
| Risk level thresholds | ≥85 Critical · ≥75 High · ≥50 Medium · else Low (+ forced High on counter-proposal; + floor: Medium if delay 6-10 days, High if delay >10 days) | `risk_engine.py` |
| Supply risk floor | max(75, supply_risk) if counter-proposal & (machine note or late delivery) | `risk_engine.py` |
| Production risk floor | max(65, production_risk) if bottleneck or counter-proposal | `risk_engine.py` |
| Shortage formula | max(0, total_needed − (reserved_stock + non-rejected PO qty)) | `root_cause_graph_engine.py` |
| Delay days | lead_time (no PO) · max(3, calc_delay) (counter-proposed) · lead_time+3 (rejected) | `root_cause_graph_engine.py` |
| FMEA Occurrence buckets | delay 0→1, ≤2→2, ≤5→3, ≤10→4, >10→5 | `supply_risk_engine.py`, `business_impact_engine.py` |
| FMEA Severity (PO status) | rejected→5, machine/breakdown→4, counter→3, pending→2, else→1 | `supply_risk_engine.py` |
| FMEA Detection (trust + alt suppliers) | trust≥85&alt≥2→1 … else→5 | `supply_risk_engine.py` |

### 9.2 File map

| Engine | File |
|---|---|
| Orchestrator / B5 overall score | `app/services/risk/risk_engine.py` |
| B1 Supply Risk (FMEA + scorecard + ML) | `app/services/risk/supply_risk_engine.py` |
| B2/B3 Production Risk (shortage ratio + ML) | `app/services/risk/production_risk_engine.py` |
| B4 Business Impact (revenue-at-risk) | `app/services/risk/business_impact_engine.py` |
| Root cause graph & delay-day logic | `app/services/risk/root_cause_graph_engine.py` |
| Production ML ensemble (6 models) | `app/services/risk/ml_production_risk_engine.py` |
| Supplier ML ensemble (6 models) | `app/services/risk/ml_supplier_risk_engine.py` |
| Model training pipeline | `backend/train_all_colab_models.py` (invoked via `app/services/risk/train_ml_models.py`) |
| Groq LLM adapter + caching | `app/services/risk/groq_llm_adapter.py` |
| Admin chatbot (consumes, doesn't compute, risk numbers) | `app/services/risk/llm_assistant_engine.py` |
| Graph sync / query mirror (Neo4j) | `app/services/risk/neo4j_graph_service.py` |
| LLM/chat/dashboard cache (DuckDB) | `app/services/risk/duckdb_cache_service.py` |
