# ==============================================================================
# MRIP - Interactive Admin Supply Chain Chatbot Engine (Multi-Turn & DuckDB)
# Purpose: Answers ONLY what the user asks. Provides transparent financial explanations
#          (explaining why revenue is $0 or $2,200), rounded ML risk numbers, and simple solutions.
# ==============================================================================

import re
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.models import RiskAssessment, SalesOrder, Product, PurchaseOrder, PurchaseOrderItem
from app.services.risk.groq_llm_adapter import call_groq_llm

from app.services.risk.root_cause_graph_engine import build_supply_chain_graph, analyze_root_cause
from app.services.risk.business_impact_engine import calculate_business_impact
from app.services.risk.duckdb_cache_service import (
    save_chat_message_to_duckdb,
    get_chat_history_from_duckdb
)


def llm_answer_question(
    question: str,
    sales_order_id: Optional[str] = None,
    chat_history: Optional[List[Dict[str, str]]] = None,
    session_id: Optional[str] = "default_admin_session",
    db: Session = None
) -> Dict[str, Any]:
    """
    Step-by-step LLM Q&A Chatbot Pipeline:
    - Step 1: Detects sales_order_id from input or DuckDB chat history.
    - Step 2: Handles simple greetings directly ("hi", "hello", "hey").
    - Step 3: Pulls supply chain risk details & financial explanation from DB.
    - Step 4: Calls Groq Qwen LLM with strict instructions (Only answer what's asked).
    - Step 5: Saves user question & assistant response to DuckDB chat history.

    Parameters:
        question (str): The user's input question (e.g. 'why is order SO-1001 delayed?').
        sales_order_id (Optional[str]): Active Sales Order ID in context.
        chat_history (Optional[List[Dict[str, str]]]): Multi-turn conversation memory.
        session_id (Optional[str]): DuckDB session identifier for history caching.
        db (Session): Database session instance.

    Returns:
        Dict[str, Any]: Assistant answer response dictionary.
    """
    sales_order_id_clean = sales_order_id.strip() if sales_order_id else None

    # Step 1: Load persistent chat history from DuckDB if client didn't pass custom history
    if not chat_history and session_id:
        chat_history = get_chat_history_from_duckdb(session_id, limit=10)

    # Step 2: Scan previous chat history to extract referenced order ID if missing
    if not sales_order_id_clean and chat_history:
        for msg in reversed(chat_history):
            match = re.search(r'SO-[A-Za-z0-9\-]+', msg.get("content", ""))
            if match:
                sales_order_id_clean = match.group(0)
                break

    # Step 3: Handle Simple Greetings Directly ("hi", "hello", "hey")
    q_clean = question.strip().lower()
    if q_clean in ["hi", "hello", "hey", "hi there", "greetings"]:
        greeting_resp = "Hi! I am your AI Supply Chain Advisor. I am here to assist you with any queries regarding supply chain risks, order delays, and financial explanations! How can I help you today?"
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
    # STEP 4: Handle Specific Sales Order Question
    # -------------------------------------------------------------------------
    if sales_order_id_clean:
        risk = db.scalar(select(RiskAssessment).where(RiskAssessment.sales_order_id == sales_order_id_clean)) if db else None
        if not risk and db:
            from app.services.risk.risk_engine import evaluate_order_risk
            try:
                risk = evaluate_order_risk(sales_order_id_clean, db)
            except Exception:
                risk = None

        so = db.scalar(select(SalesOrder).where(SalesOrder.sales_order_id == sales_order_id_clean)) if db else None
        graph = build_supply_chain_graph(sales_order_id_clean, db) if db else {}
        root_info = analyze_root_cause(graph) if graph else {}

        product = db.scalar(select(Product).where(Product.product_id == so.product_id)) if (so and db) else None
        order_value = float(product.unit_price * so.order_quantity) if (product and so) else 2200.0

        delay_days = root_info.get("delay_days", 0) or (risk.delay_days if risk else 0) or 5
        has_bottleneck = root_info.get("has_bottleneck", True)

        # Calculate transparent financial explanation reason
        impact_score, revenue_at_risk, financial_explanation = calculate_business_impact(order_value, delay_days, has_bottleneck)
        overall_risk_rounded = int(round(risk.overall_risk)) if (risk and risk.overall_risk) else 75

        # Query active Purchase Orders and PO items for this Sales Order
        pos_list = db.scalars(select(PurchaseOrder).where(PurchaseOrder.sales_order_id == sales_order_id_clean)).all() if db else []
        po_details = []
        for p in pos_list:
            items = db.scalars(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == p.purchase_order_id)).all() if db else []
            item_desc = ", ".join([f"{i.material_name} ({i.quantity} units)" for i in items])
            po_details.append(f"PO '{p.purchase_order_id}' to supplier '{p.supplier_name}' (Status: {p.status}, Items: {item_desc or 'N/A'})")

        po_context_str = "; ".join(po_details) if po_details else "No Purchase Orders issued yet"

        customer_name = so.customer_name if so else "Enterprise Client"
        product_name = graph.get("product_name", "Manufacturing Order")
        risk_level = risk.risk_level if risk else "High"
        root_cause_text = root_info.get("root_cause") or (risk.root_cause if risk else "Supplier machine breakdown delay")

        # Assemble strict Groq Qwen system prompt
        system_prompt = (
            "You are a friendly AI Supply Chain Advisor for MRIP.\n"
            "STRICT RULES:\n"
            "1. ONLY answer the specific question asked by the user. Do NOT print unrequested summary tables.\n"
            "2. Keep the answer short, simple, and easy to understand.\n"
            "3. If asked about Purchase Orders (POs), list the exact Purchase Order IDs, suppliers, statuses, and items provided in the context.\n"
            "4. If asked about financial risk or revenue, explicitly provide the financial explanation reason.\n"
            f"Context -> Order: {sales_order_id_clean} | Customer: {customer_name} | Product: {product_name}\n"
            f"Risk Level: {risk_level} ({overall_risk_rounded}/100) | Delay: {delay_days} days | Revenue at Risk: ${revenue_at_risk:,.2f}\n"
            f"Financial Explanation: {financial_explanation}\n"
            f"Root Cause: {root_cause_text}\n"
            f"Associated Purchase Orders: {po_context_str}\n"
        )

        # Call Groq API LLM adapter
        llm_answer = call_groq_llm(
            system_prompt=system_prompt,
            user_question=question,
            chat_history=chat_history
        )

        # Simple fallback generator if Groq API key is unconfigured or offline
        if not llm_answer:
            if any(keyword in q_clean for keyword in ["purchase order", "po", "pos", "supplier order", "order list"]):
                if pos_list:
                    po_lines = "\n".join([f"- **PO ID:** `{p.purchase_order_id}` | **Supplier:** {p.supplier_name} | **Status:** {p.status}" for p in pos_list])
                    llm_answer = (
                        f"### Purchase Orders for Order **{sales_order_id_clean}**:\n\n"
                        f"{po_lines}"
                    )
                else:
                    llm_answer = f"No Purchase Orders have been issued for Sales Order **{sales_order_id_clean}** yet."
            elif any(keyword in q_clean for keyword in ["financial", "revenue", "money", "cost", "dollar", "price", "risk value"]):
                llm_answer = (
                    f"### Financial Risk Breakdown for Order **{sales_order_id_clean}**:\n\n"
                    f"- **Revenue at Risk:** ${revenue_at_risk:,.2f}\n"
                    f"- **Financial Explanation:** {financial_explanation}\n"
                    f"- **Order Total Value:** ${order_value:,.2f}"
                )
            elif any(keyword in q_clean for keyword in ["solve", "solution", "fix", "action", "how", "mitigate", "do"]):
                llm_answer = (
                    f"### Step-by-Step Action Plan to Resolve Order **{sales_order_id_clean}**:\n\n"
                    f"1. **Approve Supplier Schedule:**\n"
                    f"   - The supplier requested a **{delay_days}-day delay** due to machine maintenance. Click **Approve** to accept the updated schedule.\n\n"
                    f"2. **Use Backup Warehouse Inventory:**\n"
                    f"   - Allocate spare materials from your local warehouse so factory workers continue production.\n\n"
                    f"3. **Use Express Air Freight:**\n"
                    f"   - Upgrade delivery shipping to express freight to recover lost time and protect the **${revenue_at_risk:,.2f}** order revenue.\n\n"
                    f"4. **Notify Customer:**\n"
                    f"   - Send a quick status update to **{customer_name}** confirming the delivery date."
                )
            elif any(keyword in q_clean for keyword in ["why", "delayed", "cause", "reason", "issue", "problem"]):
                llm_answer = (
                    f"Order **{sales_order_id_clean}** is delayed by **{delay_days} days**.\n\n"
                    f"- **Primary Reason:** {root_cause_text}\n"
                    f"- **Financial Explanation:** {financial_explanation}\n"
                    f"- **Risk Score:** {overall_risk_rounded}/100 ({risk_level} Risk)"
                )
            else:
                llm_answer = (
                    f"For order **{sales_order_id_clean}** ({customer_name}):\n"
                    f"The current status is **{risk_level} Risk** ({overall_risk_rounded}/100) with an estimated **{delay_days}-day delivery delay**.\n"
                    f"Financial Reason: {financial_explanation}\n"
                    f"How can I help you resolve this order?"
                )

        # Step 5: Save message turn to DuckDB persistent chat history
        save_chat_message_to_duckdb(session_id, sales_order_id_clean, "user", question)
        save_chat_message_to_duckdb(session_id, sales_order_id_clean, "assistant", llm_answer)

        return {
            "answer": llm_answer,
            "sales_order_id": sales_order_id_clean,
            "risk_level": risk_level,
            "root_cause": root_cause_text,
            "revenue_at_risk": revenue_at_risk,
            "financial_explanation": financial_explanation,
            "delay_days": delay_days
        }

    # -------------------------------------------------------------------------
    # STEP 5: Handle General Platform Query
    # -------------------------------------------------------------------------
    system_prompt = "You are a friendly AI Supply Chain Advisor for MRIP. Answer strictly and concisely."
    llm_answer = call_groq_llm(system_prompt=system_prompt, user_question=question, chat_history=chat_history)

    if not llm_answer:
        llm_answer = "Hi! I am your AI Supply Chain Advisor. Ask me any queries regarding your supply chain risks, order delays, or financial explanations!"

    save_chat_message_to_duckdb(session_id, "", "user", question)
    save_chat_message_to_duckdb(session_id, "", "assistant", llm_answer)

    return {
        "answer": llm_answer,
        "sales_order_id": sales_order_id_clean,
        "risk_level": "Overview",
        "root_cause": "System Query",
        "revenue_at_risk": 0.0,
        "financial_explanation": "$0.00 baseline",
        "delay_days": 0
    }
