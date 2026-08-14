# ==============================================================================
# MRIP - Risk Intelligence Master Orchestrator
# Purpose: Master pipeline orchestrator that imports modular analysis engines
#          (Supply Risk, Production Risk, Graph Root Cause, Business Impact, LLM)
#          and calculates unified, rounded integer risk scores in clean Python.
# ==============================================================================

import uuid
from datetime import date
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.models import (
    SalesOrder, Product, PurchaseOrder, PurchaseOrderItem,
    RiskAssessment, Notification
)


from app.services.risk.supply_risk_engine import calculate_supply_risk
from app.services.risk.production_risk_engine import calculate_production_risk
from app.services.risk.root_cause_graph_engine import build_supply_chain_graph, analyze_root_cause
from app.services.risk.business_impact_engine import calculate_business_impact
from app.services.risk.llm_assistant_engine import llm_answer_question
from app.services.risk.groq_llm_adapter import call_groq_llm
from app.services.business.business_process import process_sales_order_logic


def generate_risk_id() -> str:
    """Helper function to generate a clean risk assessment ID like 'RSK-A1B2C'."""
    random_code = uuid.uuid4().hex[:5].upper()
    return f"RSK-{random_code}"


_LEVEL_RANK = {"Low": 0, "Medium": 1, "High": 2, "Critical": 3}


def apply_delay_severity_floor(risk_level: str, delay_days: int) -> str:
    """
    A delay that's severe on its own is a real operational problem even when
    the composite score (which also weighs supply/production health) stays
    low — a healthy supplier network can still mean a 7-day-late order reads
    as "Low Risk" overall, which is technically correct but easy to miss.
    Sets a floor using the same FMEA Occurrence bucket the delay-severity
    badge on the ML Risk page shows (Severe = 6-10 days -> Medium floor,
    Critical = >10 days -> High floor). Only ever raises the level the
    numeric score already earned — never downgrades it.
    """
    floor = "High" if delay_days > 10 else "Medium" if delay_days >= 6 else None
    if floor and _LEVEL_RANK[floor] > _LEVEL_RANK.get(risk_level, 0):
        return floor
    return risk_level


def generate_ai_recommendation(
    sales_order_id: str,
    risk_level: str,
    overall_score: int,
    delay_days: int,
    root_cause: str,
    financial_explanation: str
) -> str:
    """
    Uses Groq LLM AI (Qwen model) to generate concise, actionable executive advice
    for plant managers. Uses DuckDB analytical caching for sub-millisecond retrieval.
    Falls back to clean rule template if API is offline.
    """
    if risk_level == "Low" or delay_days == 0:
        return "LOW RISK: Supply chain flow is optimal. All materials are reserved and production is on schedule."

    system_prompt = (
        "You are an AI Operations Director for a Manufacturing Plant.\n"
        "Instructions:\n"
        "Given the risk details for an order, write 1-2 concise, actionable sentences telling the plant manager exactly what steps to take right now to resolve the delay.\n"
        "Do NOT write greetings or intro text."
    )

    user_prompt = (
        f"Sales Order ID: {sales_order_id}\n"
        f"Risk Level: {risk_level} ({overall_score}/100)\n"
        f"Delivery Delay: {delay_days} days\n"
        f"Root Cause: {root_cause}\n"
        f"Financial Impact: {financial_explanation}\n\n"
        f"Provide 1-2 concise, actionable executive recommendations to resolve this delay."
    )

    ai_advice = call_groq_llm(system_prompt=system_prompt, user_question=user_prompt)
    if ai_advice and len(ai_advice.strip()) > 15:
        return ai_advice.strip()

    if overall_score >= 85:
        return "CRITICAL RISK ALERT: Issue missing purchase orders immediately and expedite supplier delivery schedules to prevent order default."
    elif overall_score >= 75:
        return "HIGH RISK ALERT: Issue missing purchase orders immediately and negotiate supplier delivery timelines to resolve the delivery delay."
    else:
        return "MODERATE RISK: Monitor supplier lead times and maintain safety stock buffer to prevent production bottlenecks."


def evaluate_order_risk(sales_order_id: str, db: Session) -> RiskAssessment:
    """
    Master Risk Intelligence Pipeline:
    - Step 1: Builds the Supply Chain Dependency Graph & performs Root Cause analysis.
    - Step 2: Queries Purchase Orders associated with THIS specific Sales Order.
    - Step 3: Evaluates B1 Supply Risk (Rule + ML Ensemble).
    - Step 4: Evaluates B2/B3 Production Risk (Rule + ML Ensemble).
    - Step 5: Evaluates B4 Business Impact & Revenue at Risk ($) with Graph LLM Explanation.
    - Step 6: Computes B5 Unified Risk Assessment Score (Rounded 0-100 Integer Blend).
    - Step 7: Persists the Risk Assessment and creates High/Critical Notifications.

    Parameters:
        sales_order_id (str): Sales Order ID to evaluate (e.g., 'SO-1001').
        db (Session): Database session instance.

    Returns:
        RiskAssessment: The saved database risk assessment record.
    """
    # -------------------------------------------------------------------------
    # STEP 1: Fetch Sales Order & Finished Product details
    # -------------------------------------------------------------------------
    sales_order = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == sales_order_id))
    if not sales_order:
        raise ValueError(f"Sales Order '{sales_order_id}' not found.")

    product = db.scalar(select(Product).where(Product.product_id == sales_order.product_id))
    order_value = (float(product.unit_price) * sales_order.order_quantity) if product else 100.0

    # -------------------------------------------------------------------------
    # STEP 2: Build Supply Chain Graph & Analyze Root Cause Bottlenecks
    # -------------------------------------------------------------------------
    supply_graph = build_supply_chain_graph(sales_order_id, db)
    root_cause_info = analyze_root_cause(supply_graph)

    # -------------------------------------------------------------------------
    # STEP 3: Fetch Purchase Orders issued strictly for THIS Sales Order
    # -------------------------------------------------------------------------
    purchase_orders = db.scalars(
        select(PurchaseOrder)
        .where(PurchaseOrder.sales_order_id == sales_order_id)
    ).all()

    # -------------------------------------------------------------------------
    # STEP 4: Calculate B1 Supply Risk Score
    # -------------------------------------------------------------------------
    total_shortage = sum(m.get("shortage", 0) for m in supply_graph.get("materials", []))
    supply_risk = int(round(calculate_supply_risk(purchase_orders, db, has_shortage=total_shortage > 0)))

    # If any PO has a counter-proposal or machine breakdown delay, boost supply risk
    has_counter_proposal = any(
        po.status in ["Counter Proposed", "Accepted"] and (
            (po.counter_proposal_notes and "machine" in po.counter_proposal_notes.lower()) or
            (po.proposed_delivery_date and po.expected_delivery_date and po.proposed_delivery_date > po.expected_delivery_date)
        ) for po in purchase_orders
    )
    if has_counter_proposal:
        supply_risk = max(75, supply_risk)

    # -------------------------------------------------------------------------
    # STEP 5: Calculate B2/B3 Production Risk Score
    # -------------------------------------------------------------------------
    production_risk = int(round(calculate_production_risk(supply_graph.get("materials", []))))
    if has_counter_proposal or root_cause_info["has_bottleneck"]:
        production_risk = max(65, production_risk)

    # -------------------------------------------------------------------------
    # STEP 6: Calculate B4 Business Impact & Revenue at Risk ($) with LLM Explanation
    # -------------------------------------------------------------------------
    business_impact, revenue_at_risk, financial_explanation = calculate_business_impact(
        order_value=order_value,
        delay_days=root_cause_info["delay_days"],
        has_bottleneck=root_cause_info["has_bottleneck"],
        root_cause_summary=root_cause_info["root_cause"]
    )
    business_impact = int(round(business_impact))
    delay_days = root_cause_info["delay_days"]

    # -------------------------------------------------------------------------
    # STEP 7: Calculate B5 Unified Overall Risk Score (Rounded 0-100 Integer Blend)
    # Formula: 40% Supply Risk + 30% Production Risk + 30% Business Impact
    # -------------------------------------------------------------------------
    overall_score = int(round((0.4 * supply_risk) + (0.3 * production_risk) + (0.3 * business_impact)))

    # Truncate text strings to fit PostgreSQL VARCHAR(500) limit cleanly
    clean_root_cause = root_cause_info['root_cause'][:480]

    # Assign Risk Level (Low, Medium, High, Critical)
    if overall_score >= 85:
        risk_level = "Critical"
    elif overall_score >= 75 or has_counter_proposal:
        risk_level = "High"
    elif overall_score >= 50:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    # Same pattern as the counter-proposal rule above, but for delay severity.
    risk_level = apply_delay_severity_floor(risk_level, delay_days)

    # Generate AI Recommendation
    recommendation = generate_ai_recommendation(
        sales_order_id=sales_order_id,
        risk_level=risk_level,
        overall_score=overall_score,
        delay_days=delay_days,
        root_cause=clean_root_cause,
        financial_explanation=financial_explanation
    )[:480]

    # Calculate Procurement Cost & Projected Profit
    po_items_all = db.scalars(
        select(PurchaseOrderItem)
        .join(PurchaseOrder, PurchaseOrderItem.purchase_order_id == PurchaseOrder.purchase_order_id)
        .where(PurchaseOrder.sales_order_id == sales_order_id, PurchaseOrder.status != "Rejected")
    ).all()
    procurement_cost = sum(float(p.total_price) if p.total_price else (p.quantity * float(p.unit_price)) for p in po_items_all)
    if procurement_cost == 0:
        res_logic = process_sales_order_logic(sales_order_id, db)
        procurement_cost = sum(s.get('est_total_price', 0.0) for s in res_logic.get('shortages', []))

    revenue_val = float(revenue_at_risk)
    projected_profit = revenue_val - procurement_cost
    profit_formula = f"Net Profit = Money In (${revenue_val:,.2f}) - Money Out (${procurement_cost:,.2f})"

    # -------------------------------------------------------------------------
    # STEP 8: Save or Update Risk Assessment Record in Database
    # -------------------------------------------------------------------------
    existing_risk = db.scalar(select(RiskAssessment).where(RiskAssessment.sales_order_id == sales_order_id))
    first_po_id = purchase_orders[0].purchase_order_id if purchase_orders else None

    if not existing_risk:
        risk_record = RiskAssessment(
            risk_id=generate_risk_id(),
            sales_order_id=sales_order_id,
            purchase_order_id=first_po_id,
            supply_risk=supply_risk,
            production_risk=production_risk,
            business_impact=business_impact,
            overall_risk=overall_score,
            risk_level=risk_level,
            recommendation=recommendation,
            root_cause=clean_root_cause,
            revenue_at_risk=revenue_at_risk,
            procurement_cost=procurement_cost,
            projected_profit=projected_profit,
            profit_formula=profit_formula,
            delay_days=delay_days,
            assessment_date=date.today()
        )
        db.add(risk_record)
        db.flush()
    else:
        risk_record = existing_risk
        risk_record.supply_risk = supply_risk
        risk_record.production_risk = production_risk
        risk_record.business_impact = business_impact
        risk_record.overall_risk = overall_score
        risk_record.risk_level = risk_level
        risk_record.recommendation = recommendation
        risk_record.root_cause = clean_root_cause
        risk_record.revenue_at_risk = revenue_at_risk
        risk_record.procurement_cost = procurement_cost
        risk_record.projected_profit = projected_profit
        risk_record.profit_formula = profit_formula
        risk_record.delay_days = delay_days
        risk_record.assessment_date = date.today()

    # -------------------------------------------------------------------------
    # STEP 9: Create Notification Alert if Risk Level is High or Critical
    # -------------------------------------------------------------------------
    if risk_level in ["High", "Critical"]:
        notification_record = Notification(
            notification_id=f"NTF-{uuid.uuid4().hex[:5].upper()}",
            risk_id=risk_record.risk_id,
            purchase_order_id=risk_record.purchase_order_id,
            message=f"[{risk_level.upper()} RISK] Order {sales_order_id}: {recommendation[:120]}...",
            notification_date=date.today(),
            status="Unread"
        )
        db.add(notification_record)

    db.commit()
    db.refresh(risk_record)
    return risk_record
