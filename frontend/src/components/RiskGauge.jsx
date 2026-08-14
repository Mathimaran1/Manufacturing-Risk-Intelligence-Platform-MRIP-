import React from 'react';

// RiskGauge: Displays the ML risk score, progress bar, delay days, and root cause
// Uses only CSS classes and variables that exist in index.css
const RiskGauge = ({ riskScore = 8, riskLevel = 'Low', delayDays = 0, rootCause = '', revenueAtRisk = null }) => {
  // Same Occurrence bucket business_impact_engine.py's calculate_fmea_occurrence
  // already uses server-side (0 -> 1, 1-2 -> 2, 3-5 -> 3, 6-10 -> 4, >10 -> 5) —
  // reused here as a severity label so "7 Days" reads as "Severe" instead of
  // being a bare number the viewer has to personally judge as long or short.
  const delaySeverity =
    delayDays <= 0 ? null
    : delayDays <= 2 ? 'Minor'
    : delayDays <= 5 ? 'Moderate'
    : delayDays <= 10 ? 'Severe'
    : 'Critical';

  const formatCompactMoney = (val) => {
    if (val == null) return null;
    const abs = Math.abs(val);
    if (abs >= 1000) return `$${(val / 1000).toFixed(1).replace(/\.0$/, '')}K`;
    return `$${val.toFixed(0)}`;
  };

  // Color, bar, and "Order Health Status" all derive from the same riskLevel
  // string the backend already computed (risk_engine.py: >=85 Critical, >=75
  // High, >=50 Medium, else Low — and a counter-proposal forces at least
  // High regardless of the numeric score). Re-deriving color from riskScore
  // with a second, different threshold set (this used to be <30/<60) meant a
  // score the backend classified as "Low" could still render with an amber
  // "At Risk" badge — the label and the color disagreeing on the same number.
  const badgeClassByLevel = { Low: 'tag-success', Medium: 'tag-warning', High: 'tag-danger', Critical: 'tag-danger' };
  const barColorByLevel = {
    Low: 'linear-gradient(90deg, #10B981 0%, #34D399 100%)',
    Medium: 'linear-gradient(90deg, #F59E0B 0%, #F59E0B 100%)',
    High: 'linear-gradient(90deg, #F59E0B 0%, #EF4444 100%)',
    Critical: 'linear-gradient(90deg, #EF4444 0%, #B91C1C 100%)'
  };
  const healthStatusByLevel = { Low: 'On Schedule', Medium: 'At Risk', High: 'Action Needed', Critical: 'Critical — Action Needed' };
  const healthColorByLevel = {
    Low: 'var(--status-success)', Medium: 'var(--status-warning)', High: 'var(--status-danger)', Critical: 'var(--status-danger)'
  };

  const getBadgeClass = () => badgeClassByLevel[riskLevel] || 'tag-warning';
  const barColor = barColorByLevel[riskLevel] || barColorByLevel.Medium;

  // "On Schedule" must mean zero projected delay — a Low overall risk score
  // can still carry a real delay_days > 0 (the risk score blends in supply/
  // production/business-impact factors beyond just the delay), so an order
  // with a 7-day projected delay was showing green "On Schedule" right next
  // to a red "7 Days" figure, contradicting itself. Delay presence now
  // overrides "On Schedule" even when the broader risk level is Low.
  const healthStatus = delayDays === 0
    ? 'On Schedule'
    : (riskLevel === 'Low' ? 'Minor Delay' : (healthStatusByLevel[riskLevel] || 'At Risk'));
  const healthColor = delayDays === 0
    ? 'var(--status-success)'
    : (riskLevel === 'Low' ? 'var(--status-warning)' : (healthColorByLevel[riskLevel] || healthColorByLevel.Medium));

  return (
    <div className="rent-card" style={{ marginBottom: '1.5rem' }}>
      {/* Header Row: Title + Risk Badge */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <h3 style={{ fontSize: '1.2rem', fontWeight: 800, color: 'var(--black-primary)' }}>
          Order Delay Risk Score
        </h3>
        <span className={`tag-badge ${getBadgeClass()}`} style={{ fontSize: '0.85rem', padding: '0.4rem 1rem' }}>
          {riskLevel} Risk ({riskScore} / 100)
        </span>
      </div>

      {/* Progress Bar */}
      <div style={{ height: '14px', background: 'var(--bg-card-muted)', borderRadius: '999px', overflow: 'hidden', marginBottom: '1.25rem', border: '1px solid var(--border-light)' }}>
        <div
          style={{
            height: '100%',
            width: `${Math.min(100, Math.max(5, riskScore))}%`,
            background: barColor,
            borderRadius: '999px',
            transition: 'width 0.5s ease'
          }}
        />
      </div>

      {/* Metrics Row: Projected Delay + Order Health */}
      <div className="grid-metrics" style={{ marginBottom: '0.75rem' }}>
        <div style={{ background: 'var(--bg-card-muted)', padding: '1rem', borderRadius: '12px', border: '1px solid var(--border-light)' }}>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontWeight: 800, textTransform: 'uppercase' }}>
            Projected Delay
          </div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', marginTop: '0.25rem', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '1.5rem', fontWeight: 900, color: delayDays > 0 ? 'var(--status-danger)' : 'var(--status-success)' }}>
              {delayDays} Days
            </span>
            {delaySeverity && (
              <span className={`tag-badge ${delaySeverity === 'Minor' ? 'tag-warning' : 'tag-danger'}`} style={{ fontSize: '0.7rem', fontWeight: 700 }}>
                {delaySeverity}
              </span>
            )}
          </div>
          {revenueAtRisk != null && (
            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontWeight: 600, marginTop: '0.3rem' }}>
              ≈ {formatCompactMoney(revenueAtRisk)} of revenue at risk
            </div>
          )}
        </div>

        <div style={{ background: 'var(--bg-card-muted)', padding: '1rem', borderRadius: '12px', border: '1px solid var(--border-light)' }}>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontWeight: 800, textTransform: 'uppercase' }}>
            Order Health Status
          </div>
          <div style={{ fontSize: '1.5rem', fontWeight: 900, color: healthColor, marginTop: '0.25rem' }}>
            {healthStatus}
          </div>
        </div>
      </div>

      {/* Root Cause Analysis — real explanation from the supply chain graph engine */}
      {rootCause && (
        <div style={{ background: 'var(--bg-card-muted)', padding: '1rem', borderRadius: '12px', border: '1px solid var(--border-light)' }}>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontWeight: 800, textTransform: 'uppercase', marginBottom: '0.35rem' }}>
            Root Cause Analysis
          </div>
          <div style={{ fontSize: '0.9rem', color: 'var(--black-primary)', fontWeight: 600, lineHeight: 1.5 }}>
            {rootCause}
          </div>
        </div>
      )}
    </div>
  );
};

export default RiskGauge;
