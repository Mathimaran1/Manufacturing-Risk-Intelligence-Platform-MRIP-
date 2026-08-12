import React from 'react';
import AIChatDrawer from '../components/AIChatDrawer';

const AIChatPage = ({ activeSOId }) => {
  return (
    <div>
      <div style={{ marginBottom: '1.5rem' }}>
        <h2 style={{ fontSize: '1.85rem', fontWeight: 900, color: 'var(--black-primary)', letterSpacing: '-0.02em' }}>
          Live AI Supply Chain Advisor
        </h2>
        <p style={{ color: 'var(--text-muted)', fontSize: '0.92rem', marginTop: '0.15rem' }}>
          Interactive conversational intelligence for order bottlenecks, delay explanations, and financial mitigation advice.
        </p>
      </div>

      <AIChatDrawer activeSOId={activeSOId || 'SO0202'} />
    </div>
  );
};

export default AIChatPage;
