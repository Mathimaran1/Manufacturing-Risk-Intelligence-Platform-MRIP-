# MRIP — Project Journey, Errors, ML/LLM, and Formula Report

This is the "start to end" story of the Manufacturing Risk Intelligence Platform (MRIP): what was built, what broke, how it was fixed, which ML models and LLM actually power it, where every risk formula came from, and how the whole thing stacks up against real-world practice.

It's written as a companion to four existing deep-dive docs already in this folder — this file tells the *story*; those tell the *spec*:

| Doc | What it covers |
|---|---|
| `RISK_CALCULATION_FORMULAS.md` | **Current, code-verified** formula reference — the source of truth this report draws from |
| `PROJECT_REPORT.md` | An earlier technical report — see the callout in §5 for what's since changed |
| `ARCHITECTURE_OVERVIEW.md` | Repo structure, component list, local run instructions |
| `SUPPLIER_PORTAL_AND_RISK_DESIGN.md` / `NEO4J_GRAPH_AND_LLM_ADVISOR.md` | Design notes for the supplier portal and the graph/LLM subsystem |

---

## 1. What MRIP is

A full-stack Manufacturing Risk Intelligence Platform: FastAPI + PostgreSQL backend, React/Vite frontend, a Neo4j-backed dependency graph, a DuckDB analytical cache, 12 trained ML classifiers (6 per risk domain), and a Groq-hosted LLM — all wired around one core loop:

```
Sales Order → BOM/Inventory check → shortage? → Purchase Order to a supplier
   → supplier Accepts / Counter-Proposes / Rejects → ML risk re-evaluation
   → root-cause + revenue-at-risk + AI recommendation → dashboards & chatbot
```

Two portals sit on top of the same data: an **Admin console** (orders, suppliers, inventory, risk, audit) and a **Supplier portal** (a supplier logs in and only ever sees/acts on their own purchase orders).

---

## 2. The journey, in phases

**Phase 1 — Data model & core business logic.** SQLAlchemy models for Products/BOM/Materials/Inventory, Suppliers, Sales & Purchase Orders, Risk Assessments, Users. The shortage-detection and stock-reservation logic in `business_process.py`, and single/multi-supplier PO allocation.

**Phase 2 — Risk intelligence.** The B1–B5 pipeline in `risk_engine.py`: a supply-risk engine (FMEA + supplier scorecard + ML), a production-risk engine (shortage ratio + ML), a business-impact/revenue-at-risk engine, a Neo4j-backed root-cause graph, and a Groq LLM layer that turns the numbers into readable explanations. Two sets of 6 ML classifiers were trained (see §5).

**Phase 3 — Frontend build.** The React admin console (Dashboard, Sales/Purchase Orders, Counter Proposals, Inventory, ML Risk & Finance, Suppliers, Audit Logs) plus the Supplier Dashboard portal, an AI chat sidebar, and the shared login flow.

**Phase 4 — Hardening pass (this session).** The bulk of the work documented in §3 and §4: this is where a working demo got turned into something whose numbers you can actually trust and whose supplier login isn't a security hole. It broke into three buckets:

- **Data-integrity bugs** — trust scores stuck at 100%, a status-string typo silently breaking accept/reject, inventory rows that didn't add up, audit log IDs that looked random instead of sequential.
- **A real security gap** — supplier "login" had no password check and a backend backdoor silently granted admin rights to any supplier session, with zero server-side data isolation between suppliers.
- **UI/UX consistency debt** — every page had invented its own status colors, table styles, and pagination pattern independently; large numbers were shown unabbreviated everywhere; several pages had redundant local headers duplicating the top navbar title.

---

## 3. Errors we faced & how we tackled them

| # | Problem | Root cause | Fix |
|---|---|---|---|
| 1 | Every supplier showed **100% trust score**, no variance | Bulk-seeded historical orders never went through live business logic, so `total_orders`/`completed_orders`/`counter_proposals` stayed at 0 for almost every supplier. The old scoring formula was also an unbounded cumulative `+1 / -2 / -10` counter that saturates at 100 for any supplier with realistic order volume, even after backfilling real counts. | Backfilled real counts from actual `PurchaseOrder.status` history, then replaced the formula with a bounded, rate-based weighted scorecard (§6.2) that can't ceiling just from having a lot of successful orders. |
| 2 | Supplier **Accept/Reject on a counter-proposal silently failed** (always 400) | The code checked for the literal string `"Counter Proposed"`, but 100% of real rows use `"Counter Proposal"` — a typo that had been broken since day one. | Added a `COUNTER_PROPOSAL_STATUSES` tuple accepting both spellings. |
| 3 | Admin clicked ✓/✗ on a counter-proposal, backend succeeded, **UI never updated** | `AdminCounterReview.jsx` held a frozen snapshot object (`selectedProposalPo`) set once and never refreshed, instead of deriving the detail card from the live list each render. | Switched to storing just the ID and deriving the current record fresh every render — once a proposal leaves the live list it automatically falls through to the next one. |
| 4 | Inventory **"Reserved" + "Available" didn't add up to "Total On Hand"** (off by 1,114 units) | 6 of 106 materials had `reserved_stock` stuck at `0` from the original seed data while `available_stock` had already been correctly depleted — the app's own `current = reserved + available` invariant was silently broken for those rows, which also skewed the shortage-remaining math. | Backfilled `reserved_stock = current_stock − available_stock` for the 6 violating rows; verified all 106 now reconcile. |
| 5 | Audit log IDs looked **random** (`LOG-A1B2C3D4`) instead of sequential like every other entity in the app | The generator used `uuid4().hex[:8]` instead of following the `PO0001`/`SO0001`/`SUP0001` convention used everywhere else. | Rewrote to a sequential `LOG0001, LOG0002, …` generator (collision-safe within one uncommitted transaction) and renumbered the existing rows by timestamp order. |
| 6 | **Supplier "login" had no real authentication** | `LoginModal.jsx` resolved a supplier's identity purely client-side (fuzzy-matching against the public supplier list) and issued a hardcoded token. The backend had a literal backdoor: that exact token string mapped to whichever admin account existed first in the DB — every "supplier" session actually ran with full admin privileges, and PO/Supplier endpoints had no per-caller scoping at all (any supplier's browser could read and act on every other supplier's data). | Added a real `role`/`supplier_id` pair to the `User` table, seeded one real bcrypt-hashed credential per supplier, removed the backdoor entirely, added ownership checks (`_require_own_po`) on every supplier-facing endpoint, and scoped the PO list query to `current_user.supplier_id` for supplier callers. Verified live: cross-supplier PO access now returns `403`, and the old backdoor token now returns `401`. |
| 7 | One supplier ID broke the numbering scheme (`SUP-WOOD` instead of `SUP0021`) | Leftover from early seed data. | Renamed it across every referencing table (`suppliers`, `purchase_orders`, `supplier_materials`, `users`) in one transaction — insert the new row first, repoint children, delete the old row last, so no foreign-key constraint is ever violated mid-migration. |
| 8 | **Revenue-at-Risk and risk level went stale** the moment a PO was accepted/countered/rejected | Risk assessment was a fully separate, manual action (triggered only from the ML Risk page or the chat assistant) — nothing in the PO accept/counter/reject lifecycle ever re-ran it. | Wired `evaluate_order_risk()` into all six PO state-change functions (supplier accept/counter/reject + admin accept-counter/reject-counter/counter), wrapped in try/except so an LLM or graph hiccup can never block the underlying PO action that already succeeded. |
| 9 | Dashboard trend chart had a large **empty band above the plotted line**, and didn't fill its card width | Two separate causes: the SVG's fixed `viewBox="0 0 700 220"` got letterboxed by the browser whenever the actual card was wider than that ratio, and the Y-axis auto-scale rounded up too aggressively to the next "nice" power-of-ten-ish number. | Tracked the container's real pixel width with a `ResizeObserver` and set the viewBox to match it exactly (1:1 scale, no letterboxing), and switched the axis-max rounding to a finer step ladder (1/1.2/1.5/2/2.5/3/4/5/6/8/10 × magnitude) instead of a coarse 1/2/5/10 one. |
| 10 | Every page had **invented its own status colors, table style, and pagination pattern** | Organic growth — each page was built independently over time. | Progressively normalized the whole app onto one shared visual language: a single `tag-badge` set (green/amber/red only, no ad-hoc blue/hex pairs), the sticky-column `grid-table` layout with a `filter-bar-gray` search+dropdown bar, and a shared K/L/M/Cr compact-number formatter for large aggregates. |

---

## 4. What "clean and dynamic" actually meant here

The recurring instruction across this session was to make every page **honest** (no fake/static numbers), **consistent** (one visual language, not five), and **legible** (black text by default, color reserved for meaning). Concretely that meant:

- No page shows a number that isn't computed live from the database at request time.
- Status is always exactly one of green/amber/red (`tag-success`/`tag-warning`/`tag-danger`) — never a bespoke color per page.
- Every data table uses the same sticky-column layout, the same filter-bar pattern, and the same "Rows per page + first/prev/next/last" pagination footer.
- Large numbers compact to `K`/`L`/`M`/`Cr` automatically past 1,000 (never a fixed decision baked into one page).
- A page's own heading duplicating the top navbar title gets removed, with any "info" content moved behind the navbar's own info icon.

---

## 5. ⚠️ A note on `PROJECT_REPORT.md`

That earlier report describes a **previous iteration** of the ML pipeline: 70,000 *synthetic* samples, 3 risk classes (Low/Medium/High), and a KNN model in the ensemble. The current code (`train_all_colab_models.py`, verified against a real training run — its output is reproduced in §6.1 below) uses **real Kaggle datasets**, **2 classes (Low/High)**, and **no KNN**. `RISK_CALCULATION_FORMULAS.md` reflects this current state accurately; `PROJECT_REPORT.md` is now historical and shouldn't be read as authoritative for the ML section. The LLM model string in both older docs (`qwen/qwen3.6-27b`) is also stale — see §7.

---

## 6. ML models — what we actually trained, and on what

MRIP runs **two independent 6-model ensembles** — one for Supplier Risk, one for Production Risk — combined via **soft voting** (probability averaging, not majority vote). Both were trained by `backend/train_all_colab_models.py`.

### 6.1 The real training run

**Supplier Risk** — dataset [`chris72407/supplier-risk-assessment`](https://www.kaggle.com/datasets/chris72407/supplier-risk-assessment) (Kaggle): **28,098 rows × 17 columns**, reduced to **12 feature columns** (`Supplier_Tier`, `Financial_Stability_Score`, `On_Time_Delivery_Rate`, `Defect_Rate`, `Geopolitical_Risk_Index`, `Lead_Time_Days`, `Alternative_Suppliers_Available`, `Contract_Length_Months`, `Environmental_Compliance`, `Previous_Disruptions`, `Delivery_Quality_Index`, `Supplier_Dependency_Score`) after dropping ID/Country/Region/Industry. Target: `Risk_Level` (Low/High).

| Model | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|
| **XGBoost** | 94.79% | 94.76% | 94.79% | 94.75% |
| Logistic Regression | 94.27% | 94.23% | 94.27% | 94.23% |
| Random Forest | 94.14% | 94.13% | 94.14% | 94.06% |
| Extra Trees | 93.87% | 93.92% | 93.87% | 93.75% |
| Gradient Boosting | 93.18% | 93.24% | 93.18% | 93.03% |
| Decision Tree | 90.52% | 90.56% | 90.52% | 90.54% |

**Production Risk** — dataset [`shahriarkabir/procurement-kpi-analysis-dataset`](https://www.kaggle.com/datasets/shahriarkabir/procurement-kpi-analysis-dataset) (Kaggle): **777 rows × 11 columns**, engineered down to **6 features** (`Quantity`, `Unit_Price`, `Negotiated_Price`, `lead_time_days` derived from `Delivery_Date − Order_Date`, `defect_rate` derived from `Defective_Units/Quantity`, `compliance_score`). Target: `risk_target` — `1` if `Order_Status` is delayed/cancelled/pending/partially-delivered **or** lead time is above the dataset median, else `0`.

| Model | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|
| **Random Forest** | 89.10% | 90.10% | 89.10% | 89.16% |
| Gradient Boosting | 87.82% | 88.81% | 87.82% | 87.88% |
| XGBoost | 86.54% | 86.67% | 86.54% | 86.57% |
| Extra Trees | 86.54% | 87.24% | 86.54% | 86.60% |
| Decision Tree | 81.41% | 81.37% | 81.41% | 81.30% |
| Logistic Regression | 80.13% | 80.12% | 80.13% | 79.96% |

Both runs use an 80/20 train/test split (`test_size=0.20, random_state=42`), the **same six algorithms** for both domains (`XGBClassifier`, `RandomForestClassifier`, `GradientBoostingClassifier`, `DecisionTreeClassifier`, `ExtraTreesClassifier`, `LogisticRegression`, all at their library defaults plus `random_state=42`), and fall back to a small locally-generated synthetic dataset with the same schema if Kaggle isn't reachable — so the pipeline never crashes without internet access, it just trains on weaker data.

Interesting result to note: **Supplier Risk is easier to predict than Production Risk** for every model (all six supplier models beat 90%, only two production models clear 87%) — reasonable, since 28k real rows with 12 informative features is a much richer training signal than 777 rows with 6 mostly-price/logistics features.

### 6.2 How the two ensembles feed the risk engine

Each ensemble outputs a soft-voted class probability, mapped onto a 0–100 score: `ml_score = P(Low)×10 + P(High)×85`. This ML score is then blended **50/50 with a rule-based heuristic** (never used alone):

- **Supply Risk** = 0.5 × (FMEA RPN-based heuristic) + 0.5 × ML score
- **Production Risk** = 0.5 × (shortage-ratio heuristic) + 0.5 × ML score

Full formulas, feature engineering, and code locations are in `RISK_CALCULATION_FORMULAS.md` §2–3 and §7.

### 6.3 The supplier trust-score formula (separate from the ML models)

Not an ML output — a deterministic weighted scorecard computed live per supplier, used as an input to the Supply Risk heuristic above and shown on the Suppliers page:

```
Promise-Keeping (40%) = 100 × (1 − counter-proposal rate)
Quality          (35%) = 100 × (1 − rejection rate)
Reliability      (15%) = 100 × completed_orders / total_orders
Compliance       (10%) = 100 if status == "Active" else 0

trust_score = 0.40·PromiseKeeping + 0.35·Quality + 0.15·Reliability + 0.10·Compliance
```

This is the formula that fixed error #1 in §3 — it's rate-based and naturally bounded to [0, 100], unlike the old cumulative counter that saturated at 100 for any supplier with a realistic order volume.

---

## 7. LLM — what's actually running, and what it's for

| | |
|---|---|
| **Provider** | Groq Cloud API |
| **Model** | `deepseek-r1-distill-qwen-32b` (verified from `backend/app/config.py`'s `GROQ_MODEL` default — no `.env` override present) |
| **Params** | `temperature=0.6`, `max_completion_tokens=2048`, `top_p=0.95` |
| **Caching** | DuckDB, keyed on a hash of `system_prompt + user_prompt`, for instant repeat responses |

DeepSeek-R1-Distill-Qwen-32B is a Qwen2.5-32B base model distilled from DeepSeek-R1's reasoning traces — that's why the codebase has explicit `<think>...</think>` tag-stripping logic in multiple places (both frontend `formatCleanText` and backend `_clean_llm_answer`): R1-distilled models routinely wrap their internal reasoning in those tags before the actual answer, and that has to be stripped before showing text to a user. (This is also the detail that pins down the real model — two of the older docs call it "Qwen 27B" or "Llama 3.3 70B", which don't match the config; deepseek-r1-distill-qwen-32b is the one actually configured and is fully consistent with the `<think>`-stripping code that exists throughout the app.)

**The LLM never computes a score.** Every numeric risk figure is pure Python/SQL/ML math (§6, §8); Groq is used purely to narrate already-computed numbers in four places, each with a deterministic non-LLM fallback if the API is unavailable:

1. Root-cause bottleneck explanation (1–2 sentences)
2. Business-impact / revenue-at-risk explanation (1 sentence)
3. Executive recommendation for the plant manager (1–2 sentences)
4. The interactive AI chat assistant (multi-turn Q&A grounded in a live database snapshot passed in the system prompt — it's instructed to answer *only* from that snapshot and never invent numbers)

---

## 8. Formulas — and whether they're "official"

This is the honest breakdown of what's a recognized industry standard vs. what's a custom design for this project.

| Formula | Is it "official"? | Reality |
|---|---|---|
| **FMEA RPN** (`Severity × Occurrence × Detection`) | **Yes.** | A genuine, widely published quality-engineering standard (used in Six Sigma, APQP, IATF 16949 automotive quality practice). The RPN *technique* is official; the specific numeric buckets we map delay-days/status/trust-score onto S/O/D (1–5 each) are our own calibration, as they always are per-organization in real FMEA use. |
| **Weighted supplier scorecard** (OTD/Quality/Reliability/Compliance) | **Concept: yes. Weights: no.** | Vendor scorecards with roughly this shape are extremely common in real procurement (similar in spirit to frameworks used by CIPS/ISM-style vendor management), but there's no single mandated percentage split — every company sets its own. Our 40/35/15/10 is a reasonable, defensible choice, not lifted from one named published standard. |
| **Soft-voting ML ensemble** (average `predict_proba` across 6 models) | **Yes.** | A standard, well-documented ensembling technique in ML practice (equivalent to scikit-learn's `VotingClassifier(voting='soft')`) — genuinely used because it measurably improves and stabilizes accuracy versus any single model. |
| **Overall Risk = 40% Supply + 30% Production + 30% Business Impact** | **No — custom.** | Conceptually similar to how real risk platforms combine sub-scores into one composite index, but this exact 40/30/30 split is a project-specific design decision, deliberately built to be tunable (see `RISK_CALCULATION_FORMULAS.md` §5 and `PROJECT_REPORT.md`'s customization guide) rather than drawn from an external standard. |
| **Revenue at Risk** (`order_value × min(1, delay_days/10)`, clamped) | **No — a simplification.** | Institutional finance's real "Value at Risk" (VaR) is a probabilistic model built on historical volatility distributions. Ours is a deterministic linear proxy appropriate for a prototype — it approximates *exposure*, it does not compute statistical VaR. |
| **Supplier ranking** (`0.4·Price + 0.3·Lead-Time + 0.3·Trust`) | **Concept: yes. Weights: no.** | This is a real technique — multi-criteria decision analysis (MCDA) — genuinely used in sourcing decisions. The specific 40/30/30 split is, again, our own tuning. |

**Bottom line:** the individual *building blocks* (FMEA, weighted scorecards, MCDA, soft-voting ensembles) are all real, recognized techniques — we didn't invent risk engineering. The specific *weights and thresholds* that combine them into MRIP's particular scores are a custom design for this project, same as any real company would tune its own scorecard.

---

## 9. How MRIP compares to real-world platforms

Commercial supply-chain risk platforms (the category includes tools like SAP Ariba Supplier Risk, Resilinc, Interos, and Everstream Analytics) generally combine four things: live external risk feeds (financial health, geopolitical/news signals, sanctions/compliance data), a supplier scorecard, a dependency-network map, and predictive analytics over historical performance.

MRIP mirrors that architecture at a prototype scale:

| Capability | Commercial platforms | MRIP |
|---|---|---|
| Supplier scorecard | Yes, proprietary weights | Yes — same shape, transparent formula (§6.3) |
| Dependency/network graph | Yes (supplier tiers, geographic risk) | Yes — Neo4j graph over BOM → Material → Supplier |
| Predictive ML risk scoring | Yes, often proprietary models on live transaction history | Yes — 12 trained classifiers (§6), on Kaggle proxy datasets rather than this org's own proprietary transaction history |
| External risk signals (news, financials, geopolitics, sanctions) | Yes, live third-party data feeds | **No** — this is the biggest honest gap. MRIP's risk inputs are internal (orders, inventory, supplier history) only |
| Financial exposure modeling | Often full VaR-style statistical modeling | Simplified deterministic proxy (§8) |
| AI-generated narrative/recommendations | Increasingly common (GenAI copilots) | Yes — Groq LLM (§7), narration-only, never scores |

The realistic way to describe MRIP: **a working, architecturally-faithful analog of the "scorecard + graph + ML + GenAI narrative" pattern real platforms use**, built and validated on internal/synthetic-proxy data rather than the live external risk feeds a commercial product would license. That's a legitimate and common scoping choice for a project at this stage — the point was to prove the pipeline and the decision logic work end-to-end, not to replace a paid external risk-data subscription.

---

## 10. Quick facts

- **Backend:** Python 3.12, FastAPI, SQLAlchemy, PostgreSQL
- **Frontend:** React + Vite
- **Cache:** DuckDB (LLM response cache, chat history, KPI scorecard)
- **Graph:** Neo4j (dependency/root-cause traversal)
- **ML:** 12 classifiers (2 domains × 6 algorithms), scikit-learn + XGBoost, soft-voting ensemble
- **LLM:** Groq API, `deepseek-r1-distill-qwen-32b`
- **Auth:** JWT (PyJWT) + bcrypt, real per-supplier accounts as of the security hardening pass in §3

For exact formulas and file locations, see `RISK_CALCULATION_FORMULAS.md`. For the repo layout and local run instructions, see `ARCHITECTURE_OVERVIEW.md`.
