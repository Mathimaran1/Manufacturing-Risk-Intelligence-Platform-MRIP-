import React from 'react';

const KPICard = ({ label, value, trend, isPositive, subtitle }) => {
  return (
    <div className="glass-card metric-card">
      <div className="metric-label">{label}</div>
      <div className="metric-val">{value}</div>
      {trend && (
        <div className={`metric-trend ${isPositive ? 'positive' : 'negative'}`}>
          <span>{isPositive ? '▲' : '▼'}</span>
          <span>{trend}</span>
        </div>
      )}
      {subtitle && (
        <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '0.4rem' }}>
          {subtitle}
        </div>
      )}
    </div>
  );
};

export default KPICard;
