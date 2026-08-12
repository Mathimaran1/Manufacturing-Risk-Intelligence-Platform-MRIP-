import React from 'react';

// RiskGauge: Displays the ML risk score, progress bar, delay days, and root cause
// Uses only CSS classes and variables that exist in index.css
const RiskGauge = ({ riskScore = 8, riskLevel = 'Low', delayDays = 0, rootCause = '' }) => {
  // Pick badge color based on risk score
  const getBadgeClass = (score) => {
    if (score < 30) return 'tag-success';
    if (score < 60) return 'tag-warning';
    return 'tag-danger';
  };

  // Pick progress bar color based on risk score
  const barColor =
    riskScore > 60
      ? 'linear-gradient(90deg, #F59E0B 0%, #EF4444 100%)'
      : riskScore > 30
      ? 'linear-gradient(90deg, #F59E0B 0%, #F59E0B 100%)'
      : 'linear-gradient(90deg, #10B981 0%, #34D399 100%)';

  return (
    <div className="rent-card" style={{ marginBottom: '1.5rem' }}>
      {/* Header Row: Title + Risk Badge */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <h3 style={{ fontSize: '1.2rem', fontWeight: 800, color: 'var(--black-primary)' }}>
          Order Delay Risk Score
        </h3>
        <span className={`tag-badge ${getBadgeClass(riskScore)}`} style={{ fontSize: '0.85rem', padding: '0.4rem 1rem' }}>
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
          <div style={{ fontSize: '1.5rem', fontWeight: 900, color: delayDays > 0 ? 'var(--status-danger)' : 'var(--status-success)', marginTop: '0.25rem' }}>
            {delayDays} Days
          </div>
        </div>

        <div style={{ background: 'var(--bg-card-muted)', padding: '1rem', borderRadius: '12px', border: '1px solid var(--border-light)' }}>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontWeight: 800, textTransform: 'uppercase' }}>
            Order Health Status
          </div>
          <div style={{ fontSize: '1.5rem', fontWeight: 900, color: riskScore < 30 ? 'var(--status-success)' : riskScore < 60 ? 'var(--status-warning)' : 'var(--status-danger)', marginTop: '0.25rem' }}>
            {riskScore < 30 ? 'On Schedule' : riskScore < 60 ? 'At Risk' : 'Action Needed'}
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
