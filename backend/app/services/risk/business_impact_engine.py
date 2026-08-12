# ==============================================================================
# MRIP - B4 Business Impact Analysis Engine (LLM-Enhanced Transparent Rationale)
# Purpose: Quantifies financial revenue at risk ($), customer order delay days,
#          computes the overall business impact score, and feeds the supply chain
#          graph & root cause analysis into Groq LLM to generate a crystal-clear,
#          transparent explanation for the Admin!
# ==============================================================================

from typing import Tuple, Optional
from app.services.risk.groq_llm_adapter import call_groq_llm


def generate_llm_transparent_explanation(
    order_value: float,
    delay_days: int,
    root_cause_summary: str
) -> str:
    """
    Uses Graph Dependency & Root Cause Bottleneck Analysis to ask Groq LLM
    for a crystal-clear, 1-sentence transparent explanation of why revenue is at risk.

    Parameters:
        order_value (float): Sales Order financial value (e.g., 2200.00).
        delay_days (int): Total calculated delay days (e.g., 8 days).
        root_cause_summary (str): Bottleneck string from graph dependency analysis.

    Returns:
        str: 1-sentence transparent explanation string.
    """
    # Step 1: On-time orders have zero dollars at risk
    if delay_days == 0 or "Optimal Supply Chain Flow" in root_cause_summary:
        return "$0.00 at risk because all materials are in warehouse stock and production is on schedule (No delay penalties)."

    # Step 2: Build a prompt asking Groq LLM to summarize the graph bottleneck transparently
    system_prompt = (
        "You are an AI Supply Chain Financial Analyst.\n"
        "Instructions:\n"
        "Summarize the supply chain graph bottleneck into exactly ONE clear, transparent sentence for an Admin dashboard.\n"
        "Do NOT write intro text or bullet points."
    )

    user_prompt = (
        f"Order Financial Value: ${order_value:,.2f}\n"
        f"Delivery Delay: {delay_days} days\n"
        f"Graph Root Cause Bottlenecks: {root_cause_summary[:300]}\n\n"
        f"Explain why ${order_value:,.2f} is at risk in 1 concise sentence."
    )

    # Call Groq LLM adapter
    llm_response = call_groq_llm(system_prompt=system_prompt, user_question=user_prompt)

    # Step 3: Use LLM explanation if available, or fall back to clean deterministic rule template
    if llm_response and len(llm_response.strip()) > 10:
        return llm_response.strip()

    # Rule-based fallback if LLM API is offline
    article = "an" if str(delay_days).startswith("8") else "a"
    return f"${order_value:,.2f} (100% of order value) at risk due to {article} {delay_days}-day supply chain delay."


def calculate_fmea_occurrence(delay_days: int) -> int:
    """
    FMEA Occurrence Rating Criteria (Traceable Methodology):
    - 0 days delay    -> Occurrence Score = 1
    - 1-2 days delay  -> Occurrence Score = 2
    - 3-5 days delay  -> Occurrence Score = 3
    - 6-10 days delay -> Occurrence Score = 4
    - >10 days delay  -> Occurrence Score = 5
    """
    if delay_days <= 0:
        return 1
    elif delay_days <= 2:
        return 2
    elif delay_days <= 5:
        return 3
    elif delay_days <= 10:
        return 4
    else:
        return 5


def calculate_business_impact(
    order_value: float,
    delay_days: int,
    has_bottleneck: bool,
    root_cause_summary: Optional[str] = None
) -> Tuple[int, float, str]:
    """
    Calculates the B4 Business Impact Analysis using traceable FMEA Occurrence methodology.

    Parameters:
        order_value (float): Total monetary value of the sales order (e.g., 2200.00).
        delay_days (int): Calculated delivery delay days (Actual - Expected).
        has_bottleneck (bool): True if there is a supply chain bottleneck or delay.
        root_cause_summary (Optional[str]): Graph root cause bottlenecks string.

    Returns:
        Tuple containing:
        - business_impact_score (int): Risk score from 0 to 100.
        - revenue_at_risk (float): Monetary amount at risk ($).
        - financial_explanation (str): LLM-generated transparent explanation.
    """
    # -------------------------------------------------------------------------
    # STEP 1: Handle Smooth / On-Time Orders (No Bottleneck or Zero Delay)
    # -------------------------------------------------------------------------
    if not has_bottleneck or delay_days <= 0:
        impact_score = 10  # Minimal baseline impact score for on-time orders
        revenue_at_risk = 0.0  # Zero dollars at risk because production is on schedule
        explanation = "$0.00 at risk because all materials are in warehouse stock and production is on schedule (No delay penalties)."
        return impact_score, revenue_at_risk, explanation

    # -------------------------------------------------------------------------
    # STEP 2: Handle Delayed / Bottleneck Orders with FMEA Occurrence Mapping
    # -------------------------------------------------------------------------
    revenue_at_risk = round(order_value, 2)

    # Calculate FMEA Occurrence score (1 to 5)
    occurrence_score = calculate_fmea_occurrence(delay_days)
    severity_score = 4 if order_value >= 5000.0 else 3

    # Independent Financial Exposure Normalization (0 to 100 Scale)
    r_max = 10000.0  # Max revenue-at-risk evaluation cap
    business_impact_score = int(min(100, max(10, (revenue_at_risk / r_max) * 100)))

    # Generate LLM-assisted transparent explanation using the graph root cause summary
    summary_text = root_cause_summary or f"Supply chain delay of {delay_days} days (FMEA Occurrence Score: {occurrence_score}/5)"
    explanation = generate_llm_transparent_explanation(order_value, delay_days, summary_text)

    return business_impact_score, revenue_at_risk, explanation

