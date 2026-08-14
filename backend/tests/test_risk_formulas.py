# ==============================================================================
# MRIP - Unit tests for pure risk-scoring formulas
# Purpose: These functions do plain math on plain inputs — no DB, no network,
#          no live Postgres/Neo4j/Groq required, so they're safe and fast to
#          run in CI on every PR (see azure-pipelines.yml, Backend stage).
# ==============================================================================

from app.models import Supplier
from app.services.supplier.supplier_interaction import compute_supplier_trust_score
from app.services.risk.supply_risk_engine import (
    calculate_fmea_rpn_supplier,
    calculate_supplier_performance_score,
)
from app.services.risk.business_impact_engine import (
    calculate_fmea_occurrence,
    calculate_business_impact,
)
from app.services.risk.risk_engine import apply_delay_severity_floor


def _supplier(**overrides):
    """Build an in-memory Supplier row — never touches the database."""
    defaults = dict(
        supplier_id="SUP-TEST",
        supplier_name="Test Supplier",
        status="Active",
        trust_score=100.0,
        total_orders=0,
        completed_orders=0,
        rejected_orders=0,
        counter_proposals=0,
    )
    defaults.update(overrides)
    return Supplier(**defaults)


def test_trust_score_defaults_and_perfect_record():
    # A brand-new supplier with no history has nothing to be penalized for.
    assert compute_supplier_trust_score(_supplier(total_orders=0)) == 100.0

    # Every order completed, nothing rejected or countered, still Active ->
    # all four weighted components (40/35/15/10) hit their max -> 100.
    perfect = _supplier(total_orders=50, completed_orders=50, rejected_orders=0, counter_proposals=0)
    assert compute_supplier_trust_score(perfect) == 100.0


def test_trust_score_drops_when_penalized_and_stays_bounded():
    # Same volume as the perfect case, but with real rejections and
    # counter-proposals mixed in -> score must fall strictly below the
    # perfect-record score and stay within [0, 100]. This formula replaced
    # an old cumulative counter that could never come back down once it hit
    # 100 (see docs/MRIP_PROJECT_JOURNEY.md, error #1).
    perfect = _supplier(total_orders=50, completed_orders=50, rejected_orders=0, counter_proposals=0)
    penalized = _supplier(total_orders=50, completed_orders=35, rejected_orders=5, counter_proposals=10)

    perfect_score = compute_supplier_trust_score(perfect)
    penalized_score = compute_supplier_trust_score(penalized)

    assert penalized_score < perfect_score
    assert 0.0 <= penalized_score <= 100.0


def test_fmea_rpn_hits_its_min_and_max_bounds():
    # Best case: no delay, healthy status, trusted supplier with backups ->
    # Occurrence=1, Severity=1, Detection=1 -> RPN=1 -> (1/125)*100.
    best = calculate_fmea_rpn_supplier(delay_days=0, po_status="Accepted", trust_score=95.0, alt_suppliers_count=3)
    assert best == round(1 / 125 * 100, 10)

    # Worst case: long delay, rejected order, low-trust single-sourced
    # supplier -> Occurrence=5, Severity=5, Detection=5 -> RPN=125 -> 100%.
    worst = calculate_fmea_rpn_supplier(delay_days=20, po_status="Rejected", trust_score=10.0, alt_suppliers_count=0)
    assert worst == 100.0


def test_supplier_performance_score_matches_manual_weighted_sum():
    # trust=90 -> OTD=90; 2/20 rejected -> quality=90; 18/20 completed ->
    # reliability=90; Active -> compliance=100. Every sub-score lands on a
    # clean number so the 40/35/15/10 blend is easy to verify by hand.
    score = calculate_supplier_performance_score(
        trust_score=90.0, total_orders=20, completed_orders=18, rejected_orders=2, supplier_status="Active"
    )
    expected = round((0.40 * 90.0) + (0.35 * 90.0) + (0.15 * 90.0) + (0.10 * 100.0), 2)
    assert score == expected == 91.0


def test_fmea_occurrence_buckets_by_delay_days():
    # 0 -> 1, 1-2 -> 2, 3-5 -> 3, 6-10 -> 4, >10 -> 5.
    assert calculate_fmea_occurrence(0) == 1
    assert calculate_fmea_occurrence(2) == 2
    assert calculate_fmea_occurrence(5) == 3
    assert calculate_fmea_occurrence(10) == 4
    assert calculate_fmea_occurrence(11) == 5


def test_business_impact_is_zero_when_order_is_on_time():
    # On-time / no bottleneck returns fixed baseline values and never touches
    # the LLM (that call only happens further down the delayed-order branch),
    # so this stays a pure, network-free check.
    impact_score, revenue_at_risk, explanation = calculate_business_impact(
        order_value=2200.0, delay_days=0, has_bottleneck=False
    )
    assert impact_score == 10
    assert revenue_at_risk == 0.0
    assert "on schedule" in explanation


def test_delay_severity_floor_only_ever_raises_the_level():
    # A Severe delay (6-10 days) floors a Low score up to Medium — this is
    # the exact real-world case that motivated the rule: SO0208 had a
    # healthy 35/100 composite score but a real 7-day delay that the
    # top-level label was otherwise hiding.
    assert apply_delay_severity_floor("Low", 7) == "Medium"
    # A Critical delay (>10 days) floors all the way up to High.
    assert apply_delay_severity_floor("Low", 11) == "High"
    # A Minor/Moderate delay (<=5 days) doesn't trigger any floor.
    assert apply_delay_severity_floor("Low", 5) == "Low"
    # The floor never downgrades a level the numeric score already earned.
    assert apply_delay_severity_floor("Critical", 7) == "Critical"
    assert apply_delay_severity_floor("High", 11) == "High"
