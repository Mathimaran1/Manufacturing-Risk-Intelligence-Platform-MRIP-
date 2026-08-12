# ==============================================================================
# MRIP - Interactive Admin Supply Chain Chatbot Engine (Multi-Turn & DuckDB)
# Purpose: Answers ONLY what the user asks. Every figure quoted to the LLM — and
#          every figure in the no-LLM fallback — comes from a live database query.
#          Nothing here is hardcoded enterprise data.
# ==============================================================================

import re
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.models import (
    RiskAssessment, SalesOrder, Product, PurchaseOrder, PurchaseOrderItem,
    Supplier, Inventory, BOM
)
from app.services.risk.groq_llm_adapter import call_groq_llm
from app.services.risk.duckdb_cache_service import (
    save_chat_message_to_duckdb,
    get_chat_history_from_duckdb
)


def _clean_llm_answer(answer: Optional[str]) -> str:
    if not answer:
        return ""
    answer = re.sub(r'<think>[\s\S]*?(?:</think>|$)', '', answer, flags=re.IGNORECASE).strip()
    answer = re.sub(r'\*\*([^*]+)\*\*', r'\1', answer)
    answer = re.sub(r'[\U00010000-\U0010ffff]', '', answer).strip()
    return answer


def _build_universal_context(db: Session) -> str:
    """Assembles a live, DB-grounded enterprise snapshot for the Universal AI Advisor."""
    total_so = db.scalar(select(func.count(SalesOrder.sales_order_id))) or 0
    total_order_value = db.scalar(
        select(func.sum(SalesOrder.order_quantity * Product.unit_price))
        .join(Product, SalesOrder.product_id == Product.product_id)
    ) or 0

    status_rows = db.execute(
        select(SalesOrder.status, func.count(SalesOrder.sales_order_id)).group_by(SalesOrder.status)
    ).all()
    status_summary = ", ".join(f"{count} {status}" for status, count in status_rows) or "no sales orders yet"

    top_orders = db.execute(
        select(SalesOrder, Product, RiskAssessment)
        .join(Product, SalesOrder.product_id == Product.product_id)
        .outerjoin(RiskAssessment, RiskAssessment.sales_order_id == SalesOrder.sales_order_id)
        .order_by((SalesOrder.order_quantity * Product.unit_price).desc())
        .limit(6)
    ).all()
    top_orders_lines = []
    for idx, (so, prod, risk) in enumerate(top_orders, start=1):
        revenue = so.order_quantity * float(prod.unit_price)
        profit_line = f"\n   Est. Profit: ${float(risk.projected_profit):,.2f}" if risk and risk.projected_profit is not None else ""
        top_orders_lines.append(
            f"{idx}. {so.sales_order_id} ({so.customer_name}) - {prod.product_name}\n"
            f"   Quantity: {so.order_quantity} units @ ${float(prod.unit_price):,.2f}/unit\n"
            f"   Revenue: ${revenue:,.2f}{profit_line}\n"
            f"   Status: {so.status}"
        )
    top_orders_text = "\n\n".join(top_orders_lines) or "No sales orders recorded yet."

    high_risk = db.execute(
        select(RiskAssessment, SalesOrder)
        .join(SalesOrder, RiskAssessment.sales_order_id == SalesOrder.sales_order_id)
        .where(RiskAssessment.risk_level.in_(["High", "Critical"]))
        .order_by(RiskAssessment.overall_risk.desc())
        .limit(5)
    ).all()
    high_risk_lines = [
        f"{i}. {r.sales_order_id} ({so.product_name} - {so.order_quantity}u for {so.customer_name})\n"
        f"   Risk: {float(r.overall_risk)}/100 ({r.risk_level}), +{r.delay_days or 0} days delay\n"
        f"   Root cause: {r.root_cause or 'Not specified'}"
        for i, (r, so) in enumerate(high_risk, start=1)
    ]
    high_risk_text = "\n\n".join(high_risk_lines) or "No orders currently flagged High or Critical risk."

    total_stock = db.scalar(select(func.sum(Inventory.current_stock))) or 0
    low_stock_rows = db.execute(
        select(Inventory.material_name, Inventory.available_stock)
        .where(Inventory.inventory_status.in_(["Critical Stock", "Low Stock"]))
        .order_by(Inventory.available_stock.asc())
        .limit(5)
    ).all()
    low_stock_text = "\n".join(f"- {name}: {stock} units available" for name, stock in low_stock_rows) \
        or "No materials currently at Low or Critical stock."

    total_suppliers = db.scalar(select(func.count(Supplier.supplier_id))) or 0
    top_suppliers = db.execute(
        select(Supplier.supplier_name, Supplier.trust_score, Supplier.status)
        .order_by(Supplier.trust_score.desc())
        .limit(5)
    ).all()
    suppliers_text = "\n".join(f"- {name}: {float(trust):.1f}% trust score ({status})" for name, trust, status in top_suppliers) \
        or "No suppliers on file."

    total_products = db.scalar(select(func.count(Product.product_id))) or 0
    category_rows = db.execute(
        select(Product.category, func.count(Product.product_id)).group_by(Product.category)
    ).all()
    categories_text = ", ".join(f"{count} {cat}" for cat, count in category_rows) or "no products cataloged"

    return (
        f"CUSTOMER DEMAND: {total_so} Sales Orders, Total Order Value ${float(total_order_value):,.2f}\n"
        f"Production Pipeline: {status_summary}\n\n"
        f"TOP ORDERS BY REVENUE:\n{top_orders_text}\n\n"
        f"HIGH-RISK / DELAYED ORDERS:\n{high_risk_text}\n\n"
        f"WAREHOUSE: {total_stock:,} total units in stock across all materials.\n"
        f"Low/Critical Stock Materials:\n{low_stock_text}\n\n"
        f"SUPPLIER NETWORK: {total_suppliers} suppliers on file. Top by trust score:\n{suppliers_text}\n\n"
        f"PRODUCT CATALOG: {total_products} products across categories ({categories_text})\n\n"
        f"ML RISK ENGINE: every order's risk score is computed live by an ensemble of trained models "
        f"(XGBoost, Random Forest, Gradient Boosting, Extra Trees, Decision Tree, Logistic Regression) "
        f"blended with the supply-chain dependency graph. Live model accuracy metrics are on the ML Risk & Finance page."
    )


def _build_selective_context(db: Session, target_so_id: str) -> Optional[Dict[str, Any]]:
    """Assembles a live, DB-grounded snapshot for one Sales Order (Order Deep Dive mode)."""
    so = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == target_so_id))
    if not so:
        return None

    risk = db.scalar(select(RiskAssessment).where(RiskAssessment.sales_order_id == target_so_id))
    if not risk:
        # No assessment exists yet — compute one live rather than fabricating numbers
        from app.services.risk.risk_engine import evaluate_order_risk
        try:
            risk = evaluate_order_risk(target_so_id, db)
        except Exception:
            risk = None

    product = db.scalar(select(Product).where(Product.product_id == so.product_id))
    order_value = so.order_quantity * float(product.unit_price) if product else None

    bom_rows = db.scalars(select(BOM).where(BOM.product_id == so.product_id)).all()

    pos = db.scalars(select(PurchaseOrder).where(PurchaseOrder.sales_order_id == target_so_id)).all()
    po_ids = [p.purchase_order_id for p in pos]
    items = db.scalars(
        select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id.in_(po_ids))
    ).all() if po_ids else []
    items_by_po: Dict[str, List[PurchaseOrderItem]] = {}
    for it in items:
        items_by_po.setdefault(it.purchase_order_id, []).append(it)

    po_lines = []
    for po in pos:
        po_items = items_by_po.get(po.purchase_order_id, [])
        if po_items:
            for it in po_items:
                po_lines.append(
                    f"{po.purchase_order_id} - {po.supplier_name}\n"
                    f"   Component: {it.material_name} | Qty: {it.quantity:,} units @ ${float(it.unit_price):.2f} | Total: ${float(it.total_price):,.2f}\n"
                    f"   Status: {po.status} | Expected Delivery: {po.expected_delivery_date}"
                )
        else:
            po_lines.append(
                f"{po.purchase_order_id} - {po.supplier_name} | Status: {po.status} | Expected Delivery: {po.expected_delivery_date}"
            )

    bom_lines = [
        f"{b.material_name} ({b.material_id}) - {b.quantity_required} required per unit -> "
        f"{b.quantity_required * so.order_quantity:,} units total for this order"
        for b in bom_rows
    ]

    return {
        "so": so, "risk": risk, "product": product, "order_value": order_value,
        "bom_lines": bom_lines, "po_lines": po_lines, "po_count": len(pos),
    }


def llm_answer_question(
    question: str,
    sales_order_id: Optional[str] = None,
    mode: Optional[str] = "universal",
    chat_history: Optional[List[Dict[str, str]]] = None,
    session_id: Optional[str] = "default_admin_session",
    db: Session = None
) -> Dict[str, Any]:
    """
    Step-by-step LLM Q&A Chatbot Pipeline supporting Universal Enterprise & Order Deep-Dive modes:
    - Mode 'universal': Answers system-wide KPI metrics, supplier rankings, delayed orders, and product catalog.
    - Mode 'selective': Answers deep-dive customer, BOM, PO, and ML risk for the chosen Sales Order.
    """
    sales_order_id_clean = sales_order_id.strip() if sales_order_id else None
    q_clean = (question or "").strip().lower()

    if not chat_history and session_id:
        chat_history = get_chat_history_from_duckdb(session_id, limit=10)

    if q_clean in ["hi", "hello", "hey", "hi there", "greetings"]:
        greeting_resp = (
            "Hello! I am your MRIP AI Operations Advisor.\n\n"
            "- In Universal Chat: Ask about overall KPIs, suppliers, warehouse stockouts, top orders, or delayed orders.\n"
            "- In Order Specific: Inspect exact BOM raw materials, linked POs, and ML risk for any sales order."
        )
        if session_id:
            save_chat_message_to_duckdb(session_id, sales_order_id_clean or "", "user", question)
            save_chat_message_to_duckdb(session_id, sales_order_id_clean or "", "assistant", greeting_resp)
        return {
            "answer": greeting_resp,
            "sales_order_id": sales_order_id_clean,
            "risk_level": "Normal",
            "root_cause": "Greeting",
            "revenue_at_risk": 0.0,
            "delay_days": 0
        }

    # -------------------------------------------------------------------------
    # MODE 1: UNIVERSAL AI OPERATIONS ADVISOR (Enterprise-Wide, DB-Grounded)
    # -------------------------------------------------------------------------
    is_universal_query = (
        mode == "universal" or
        not sales_order_id_clean or
        any(k in q_clean for k in ["kpi", "summary", "delayed orders", "how many", "all orders", "revenue", "suppliers", "products", "stockout", "capacity", "overview", "xgboost", "accuracy", "focus", "profit", "profitable"])
    )

    if is_universal_query and mode != "selective":
        live_context = _build_universal_context(db) if db is not None else "No database session available."

        system_prompt = (
            "You are the Universal AI Operations Advisor for the MRIP Manufacturing Intelligence Platform.\n"
            "Answer ONLY using the LIVE ENTERPRISE CONTEXT below, which was just queried from the live database. "
            "Do not invent numbers that are not present in this context.\n\n"
            f"LIVE ENTERPRISE CONTEXT:\n{live_context}\n\n"
            "STRICT FORMATTING & ACCURACY RULES:\n"
            "1. NEVER use bold asterisks (do NOT use ** or *). Output only clean plain text.\n"
            "2. NEVER use emoji icons (NO emojis at all).\n"
            "3. Provide exact, complete numerical values as given in the context.\n"
            "4. Format answers with clean simple bullet points (- ).\n"
            "5. When listing more than one item (orders, suppliers, materials, etc.), put each item's "
            "fields on their own indented sub-lines (Revenue, Profit, Status, Risk, etc. each on a new "
            "line) and leave a blank line between items — never chain fields on one line with -> or | "
            "separators, that is hard to read.\n"
            "6. Keep replies focused: answer only what was asked, don't restate the entire context."
        )

        llm_answer = _clean_llm_answer(call_groq_llm(
            system_prompt=system_prompt,
            user_question=question,
            chat_history=chat_history
        ))

        if not llm_answer:
            # LLM unavailable — fall back to the same live data, plainly formatted (never fabricated)
            llm_answer = (
                "AI advisor is temporarily unavailable, so here is the live enterprise snapshot instead:\n\n"
                f"{live_context}"
            )

        if session_id:
            save_chat_message_to_duckdb(session_id, "", "user", question)
            save_chat_message_to_duckdb(session_id, "", "assistant", llm_answer)

        return {
            "answer": llm_answer,
            "sales_order_id": None,
            "risk_level": "Overview",
            "root_cause": "Universal Enterprise Query",
            "revenue_at_risk": 0.0,
            "financial_explanation": "Live enterprise-wide query",
            "delay_days": 0
        }

    # -------------------------------------------------------------------------
    # MODE 2: SELECTIVE SALES ORDER CHAT (Targeted Order Deep Dive, DB-Grounded)
    # -------------------------------------------------------------------------
    target_so_id = sales_order_id_clean or "SO0001"
    ctx = _build_selective_context(db, target_so_id) if db is not None else None

    if ctx is None:
        not_found_answer = f"Sales Order '{target_so_id}' was not found in the database."
        if session_id:
            save_chat_message_to_duckdb(session_id, target_so_id, "user", question)
            save_chat_message_to_duckdb(session_id, target_so_id, "assistant", not_found_answer)
        return {
            "answer": not_found_answer,
            "sales_order_id": target_so_id,
            "risk_level": "Unknown",
            "root_cause": "Sales order not found",
            "revenue_at_risk": 0.0,
            "delay_days": 0
        }

    so, risk, product = ctx["so"], ctx["risk"], ctx["product"]
    customer_name = so.customer_name
    product_name = so.product_name
    order_qty = so.order_quantity
    order_value = ctx["order_value"]
    risk_score = float(risk.overall_risk) if risk else None
    risk_level = risk.risk_level if risk else "Not Evaluated"
    delay_days = risk.delay_days if risk else 0
    root_cause_text = risk.root_cause if risk else "This order has not been risk-evaluated yet."
    recommendation_text = risk.recommendation if risk else "Run an ML risk evaluation for this order to get a recommendation."
    po_lines_context = "\n\n".join(ctx["po_lines"]) or "No purchase orders have been issued for this sales order yet."
    bom_lines_context = "\n".join(ctx["bom_lines"]) or "No BOM is defined for this product."

    order_value_text = f"${order_value:,.2f}" if order_value is not None else "unavailable (no unit price on file)"
    risk_score_text = f"{risk_score} / 100 ({risk_level} Risk)" if risk_score is not None else "Not yet evaluated"

    system_prompt = (
        f"You are the Order Deep Dive AI Advisor for Sales Order {target_so_id}.\n"
        "Answer ONLY using the LIVE ORDER CONTEXT below, which was just queried from the live database. "
        "Do not invent numbers that are not present in this context.\n\n"
        f"LIVE ORDER CONTEXT:\n"
        f"- Sales Order ID: {target_so_id}\n"
        f"- Customer Name: {customer_name}\n"
        f"- Product: {product_name} ({order_qty} units)\n"
        f"- Total Order Value: {order_value_text}\n"
        f"- ML Risk Score: {risk_score_text}\n"
        f"- Predicted Delay: +{delay_days} Days\n"
        f"- Bottleneck Root Cause: {root_cause_text}\n"
        f"- ML Recommendation: {recommendation_text}\n"
        f"- Bill of Materials:\n{bom_lines_context}\n"
        f"- Linked Purchase Orders ({ctx['po_count']} Total):\n{po_lines_context}\n\n"
        "STRICT FORMATTING & ACCURACY RULES:\n"
        "1. NEVER use bold asterisks (do NOT use ** or *). Output only clean plain text.\n"
        "2. NEVER use emoji icons (NO emojis at all).\n"
        "3. Provide exact numerical values as given in the context.\n"
        "4. Answer ONLY what the user asks regarding this specific sales order.\n"
        "5. When listing more than one item (POs, BOM materials, etc.), put each item's fields on "
        "their own indented sub-lines and leave a blank line between items — never chain fields on "
        "one line with -> or | separators."
    )

    llm_answer = _clean_llm_answer(call_groq_llm(
        system_prompt=system_prompt,
        user_question=question,
        chat_history=chat_history
    ))

    if not llm_answer:
        # LLM unavailable — fall back to the same live data, plainly formatted (never fabricated)
        llm_answer = (
            f"AI advisor is temporarily unavailable — here is the live data for {target_so_id} instead:\n\n"
            f"Customer: {customer_name}\n"
            f"Product: {product_name} ({order_qty:,} units, {order_value_text})\n"
            f"Risk: {risk_score_text}, +{delay_days} Days Delay\n"
            f"Root Cause: {root_cause_text}\n"
            f"Recommendation: {recommendation_text}\n\n"
            f"Bill of Materials:\n{bom_lines_context}\n\n"
            f"Linked Purchase Orders ({ctx['po_count']} Total):\n{po_lines_context}"
        )

    if session_id:
        save_chat_message_to_duckdb(session_id, target_so_id, "user", question)
        save_chat_message_to_duckdb(session_id, target_so_id, "assistant", llm_answer)

    return {
        "answer": llm_answer,
        "sales_order_id": target_so_id,
        "risk_level": risk_level,
        "root_cause": root_cause_text,
        "revenue_at_risk": float(risk.revenue_at_risk) if risk and risk.revenue_at_risk else 0.0,
        "financial_explanation": f"Fulfillment exposure for {product_name}",
        "delay_days": delay_days
    }
