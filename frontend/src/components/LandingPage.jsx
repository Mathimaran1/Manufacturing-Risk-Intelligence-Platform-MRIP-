import React from 'react';

const LandingPage = ({ onOpenLogin }) => {
  return (
    <div style={{ maxWidth: '1150px', margin: '0 auto', padding: '0 1rem' }}>
      {/* Hero Header Section */}
      <div style={{ maxWidth: '920px', margin: '1.5rem auto 3rem', textAlign: 'center' }}>
        <div
          style={{
            display: 'inline-block',
            padding: '0.45rem 1.25rem',
            borderRadius: '9999px',
            background: '#F0F9FF',
            border: '1px solid #BAE6FD',
            color: '#0369A1',
            fontSize: '0.82rem',
            fontWeight: 900,
            letterSpacing: '0.04em',
            marginBottom: '1.25rem'
          }}
        >
          SMART FACTORY & SUPPLY CHAIN ASSISTANT (MRIP)
        </div>

        <h1 style={{ fontSize: '3.2rem', fontWeight: 900, lineHeight: 1.18, color: '#0F172A', letterSpacing: '-0.03em', margin: '0 0 1.25rem' }}>
          Smart Software That Keeps Your Factory Running
          <span
            style={{
              display: 'block',
              marginTop: '0.35rem',
              color: '#0284C7',
              fontWeight: 900
            }}
          >
            Without Order Delays or Extra Material Costs.
          </span>
        </h1>

        <p style={{ margin: '0 auto 2.25rem', fontSize: '1.1rem', color: '#475569', lineHeight: 1.65, maxWidth: '780px', fontWeight: 500 }}>
          MRIP helps factory teams automatically check warehouse stock, buy missing materials from trusted suppliers, track supplier delivery proposals, and stop order delays before they happen.
        </p>

        <div style={{ display: 'flex', justifyContent: 'center' }}>
          <button
            className="btn-dark"
            style={{
              padding: '0.9rem 2.5rem',
              fontSize: '1.05rem',
              fontWeight: 800,
              borderRadius: '10px',
              boxShadow: '0 4px 14px rgba(15, 23, 42, 0.2)',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.5rem',
              cursor: 'pointer'
            }}
            onClick={onOpenLogin}
          >
            Get Started &rarr;
          </button>
        </div>
      </div>

      {/* Clear & Perfectly Aligned 4-Step Project Workflow */}
      <div className="rent-card" style={{ marginBottom: '3.5rem', padding: '2.5rem 2rem', borderRadius: '16px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
        <div style={{ textAlign: 'center', marginBottom: '2.5rem' }}>
          <span className="tag-badge tag-sky" style={{ fontSize: '0.82rem', padding: '0.45rem 1.2rem', fontWeight: 800 }}>
            HOW THIS PROJECT WORKS
          </span>
          <h2 style={{ fontSize: '2.1rem', fontWeight: 900, color: '#0F172A', margin: '0.65rem 0 0.4rem', letterSpacing: '-0.02em' }}>
            How MRIP Helps Your Factory in 4 Easy Steps
          </h2>
          <p style={{ color: '#64748B', fontSize: '1rem', maxWidth: '750px', margin: '0 auto', lineHeight: 1.5 }}>
            Here is a simple step-by-step breakdown of how MRIP manages customer orders from start to finish.
          </p>
        </div>

        {/* 2x2 Balanced Grid Layout for Perfect Symmetry */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(2, 1fr)',
            gap: '1.5rem'
          }}
        >
          {/* Step 1 */}
          <div
            style={{
              background: '#F8FAFC',
              padding: '1.75rem 1.6rem',
              borderRadius: '14px',
              border: '1px solid #E2E8F0',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'flex-start',
              boxShadow: '0 2px 6px rgba(15, 23, 42, 0.02)'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.75rem' }}>
              <span style={{ background: '#0284C7', color: '#FFFFFF', fontWeight: 900, fontSize: '0.72rem', padding: '0.2rem 0.65rem', borderRadius: '9999px' }}>
                Step 01
              </span>
            </div>
            <h3 style={{ fontSize: '1.15rem', fontWeight: 900, color: '#0F172A', margin: '0 0 0.6rem' }}>
              Check Stock for New Orders
            </h3>
            <p style={{ fontSize: '0.92rem', color: '#475569', lineHeight: 1.65, margin: 0 }}>
              When a customer orders products (like desks or racks), MRIP automatically checks how many raw materials (wood, steel, screws) are needed and reserves what is already in your warehouse.
            </p>
          </div>

          {/* Step 2 */}
          <div
            style={{
              background: '#F8FAFC',
              padding: '1.75rem 1.6rem',
              borderRadius: '14px',
              border: '1px solid #E2E8F0',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'flex-start',
              boxShadow: '0 2px 6px rgba(15, 23, 42, 0.02)'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.75rem' }}>
              <span style={{ background: '#0284C7', color: '#FFFFFF', fontWeight: 900, fontSize: '0.72rem', padding: '0.2rem 0.65rem', borderRadius: '9999px' }}>
                Step 02
              </span>
            </div>
            <h3 style={{ fontSize: '1.15rem', fontWeight: 900, color: '#0F172A', margin: '0 0 0.6rem' }}>
              Buy Missing Items from Best Suppliers
            </h3>
            <p style={{ fontSize: '0.92rem', color: '#475569', lineHeight: 1.65, margin: 0 }}>
              If materials are missing, MRIP picks the best trusted suppliers based on cost and speed. It splits large orders between suppliers and offers fast emergency rush options if needed.
            </p>
          </div>

          {/* Step 3 */}
          <div
            style={{
              background: '#F8FAFC',
              padding: '1.75rem 1.6rem',
              borderRadius: '14px',
              border: '1px solid #E2E8F0',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'flex-start',
              boxShadow: '0 2px 6px rgba(15, 23, 42, 0.02)'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.75rem' }}>
              <span style={{ background: '#0284C7', color: '#FFFFFF', fontWeight: 900, fontSize: '0.72rem', padding: '0.2rem 0.65rem', borderRadius: '9999px' }}>
                Step 03
              </span>
            </div>
            <h3 style={{ fontSize: '1.15rem', fontWeight: 900, color: '#0F172A', margin: '0 0 0.6rem' }}>
              Review Supplier Proposals
            </h3>
            <p style={{ fontSize: '0.92rem', color: '#475569', lineHeight: 1.65, margin: 0 }}>
              If a supplier requests extra delivery days or price changes, MRIP alerts the manager so they can easily click "Approve" or automatically pass the order to another supplier.
            </p>
          </div>

          {/* Step 4 */}
          <div
            style={{
              background: '#F8FAFC',
              padding: '1.75rem 1.6rem',
              borderRadius: '14px',
              border: '1px solid #E2E8F0',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'flex-start',
              boxShadow: '0 2px 6px rgba(15, 23, 42, 0.02)'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.75rem' }}>
              <span style={{ background: '#0284C7', color: '#FFFFFF', fontWeight: 900, fontSize: '0.72rem', padding: '0.2rem 0.65rem', borderRadius: '9999px' }}>
                Step 04
              </span>
            </div>
            <h3 style={{ fontSize: '1.15rem', fontWeight: 900, color: '#0F172A', margin: '0 0 0.6rem' }}>
              AI Risk Forecast & Chat Advisor
            </h3>
            <p style={{ fontSize: '0.92rem', color: '#475569', lineHeight: 1.65, margin: 0 }}>
              MRIP predicts if an order will be delayed, calculates factory net profit, and provides a built-in AI Assistant to answer any questions about order status.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default LandingPage;
