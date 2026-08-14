import React, { useEffect, useState } from 'react';
import { calculateMLRisk, getSalesOrders, getProducts, getBOMComponentsForProduct, getSupplierRecommendation } from '../services/mripService';
import RiskGauge from '../components/RiskGauge';

// RiskPage: ML Risk & Financial Analysis page
const RiskPage = ({ activeSOId }) => {
  const [soId, setSoId] = useState(activeSOId || '');
  const [orders, setOrders] = useState([]);
  const [products, setProducts] = useState([]);
  const [risk, setRisk] = useState(null);
  const [riskError, setRiskError] = useState(false);
  const [loading, setLoading] = useState(false);
  const [showInfoModal, setShowInfoModal] = useState(false);
  const [bomComponents, setBomComponents] = useState([]);
  const [bomLoading, setBomLoading] = useState(false);
  const [showDelayFormula, setShowDelayFormula] = useState(false);

  // Top navbar info icon (Navbar.jsx) dispatches this for activeTab === 'risk'
  useEffect(() => {
    const handleOpenInfo = () => setShowInfoModal(true);
    window.addEventListener('mrip-open-risk-info', handleOpenInfo);
    return () => window.removeEventListener('mrip-open-risk-info', handleOpenInfo);
  }, []);

  // Step 1: Load all sales orders & product catalog for the dropdown
  useEffect(() => {
    Promise.all([
      getSalesOrders().catch(() => []),
      getProducts().catch(() => [])
    ]).then(([orderData, prodData]) => {
      const rawOrders = Array.isArray(orderData) ? orderData : [];
      const sorted = [...rawOrders].sort((a, b) => {
        const numA = parseInt((a.sales_order_id || '').replace(/\D/g, ''), 10) || 0;
        const numB = parseInt((b.sales_order_id || '').replace(/\D/g, ''), 10) || 0;
        return numB - numA;
      });

      setOrders(sorted);
      setProducts(prodData || []);

      if (sorted.length > 0) {
        // Validate if current activeSOId/soId exists in the real orders database
        const isValid = sorted.some(o => o.sales_order_id === (activeSOId || soId));
        if (isValid) {
          setSoId(activeSOId || soId);
        } else {
          // If invalid or missing, default to the first real sales order in DB
          setSoId(sorted[0].sales_order_id);
        }
      }
    });
  }, []);

  // Step 2: Run ML risk evaluation when an order is selected
  const handleEvaluate = async (targetId) => {
    if (!targetId) return;
    setLoading(true);
    setRiskError(false);
    try {
      const result = await calculateMLRisk(targetId);
      setRisk(result);
    } catch (err) {
      console.error('Error calculating risk:', err);
      setRisk(null);
      setRiskError(true);
    } finally {
      setLoading(false);
    }
  };

  // Step 2b: Load real BOM components (+ live supplier pricing) for the selected order's product
  useEffect(() => {
    const selected = orders.find(o => o.sales_order_id === soId);
    const productId = selected?.product_id;
    if (!productId) {
      setBomComponents([]);
      return;
    }
    let cancelled = false;
    setBomLoading(true);
    getBOMComponentsForProduct(productId)
      .then(async (items) => {
        const enriched = await Promise.all((items || []).map(async (item) => {
          try {
            const rec = await getSupplierRecommendation(item.material_id, item.quantity_required || 1);
            const top = rec?.recommendations?.[0];
            return { ...item, unit_cost: top?.unit_price ?? null, supplier_name: top?.supplier_name ?? null };
          } catch (e) {
            return { ...item, unit_cost: null, supplier_name: null };
          }
        }));
        if (!cancelled) setBomComponents(enriched);
      })
      .catch(() => { if (!cancelled) setBomComponents([]); })
      .finally(() => { if (!cancelled) setBomLoading(false); });
    return () => { cancelled = true; };
  }, [soId, orders]);

  // Re-evaluate whenever soId changes
  useEffect(() => {
    if (soId && orders.some(o => o.sales_order_id === soId)) {
      handleEvaluate(soId);
    }
  }, [soId]);

  // Sync when parent activeSOId prop changes to a valid order
  useEffect(() => {
    if (activeSOId && activeSOId !== soId && orders.some(o => o.sales_order_id === activeSOId)) {
      setSoId(activeSOId);
    }
  }, [activeSOId, orders]);

  // Find selected order details from database
  const selectedSO = orders.find(o => o.sales_order_id === soId) || orders[0];
  const currentSOId = selectedSO?.sales_order_id || soId || 'SO9782';
  const prodName = selectedSO?.product_name || 'Desk';
  const qty = selectedSO?.order_quantity || 10;

  // Look up unit price from the real product catalog only
  const matchedProd = products.find(p => p.product_name === prodName);
  const unitPrice = matchedProd?.unit_price ?? null;

  // Dynamic financial metrics based on actual BOM raw material components + live supplier pricing
  const totalRevenue = unitPrice != null ? qty * unitPrice : null;
  const numComponents = bomComponents.length;
  const hasFullBomPricing = bomComponents.length > 0 && bomComponents.every(item => item.unit_cost != null);
  const bomCostPerUnit = bomComponents.reduce((sum, item) => sum + ((item.unit_cost || 0) * (item.quantity_required || 1)), 0);
  const totalBomCost = hasFullBomPricing ? qty * bomCostPerUnit : null;
  const netProfit = (totalRevenue != null && totalBomCost != null) ? totalRevenue - totalBomCost : null;
  const marginPct = (netProfit != null && totalRevenue > 0) ? ((netProfit / totalRevenue) * 100).toFixed(1) : null;

  // Dynamic risk details — sourced entirely from the backend ML evaluation, no fabricated defaults
  const riskScore = risk ? Math.round(risk.overall_risk ?? 0) : null;
  const riskLevel = risk?.risk_level ?? null;
  const delayDays = risk?.delay_days ?? null;
  const rootCause = risk?.root_cause ?? null;
  const revenueAtRisk = (totalRevenue != null && delayDays > 0) ? totalRevenue * (delayDays / 30) : null;

  // Helpers: compact K/L/Cr amounts so large revenue/cost figures stay readable
  const formatAmount = (val) => {
    if (val == null || isNaN(val)) return 'N/A';
    const num = Number(val);
    const abs = Math.abs(num);
    const trim = (n) => n.toFixed(1).replace(/\.0$/, '');
    if (abs >= 10000000) return `$${trim(num / 10000000)}Cr`;
    if (abs >= 1000000) return `$${trim(num / 1000000)}M`;
    if (abs >= 100000) return `$${trim(num / 100000)}L`;
    if (abs >= 1000) return `$${trim(num / 1000)}K`;
    return '$' + Math.round(num).toLocaleString('en-US');
  };

  return (
    <div>
      {/* Sales Order Selector */}
      <div className="rent-card" style={{ marginBottom: '1.5rem' }}>
        <div style={{ display: 'flex', gap: '1rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: '260px' }}>
            <label className="form-label">Select Sales Order to Evaluate</label>
            <select
              className="form-select"
              value={currentSOId}
              onChange={(e) => setSoId(e.target.value)}
              style={{ fontWeight: 800, marginTop: '0.3rem' }}
            >
              {orders.length === 0 ? (
                <option value="">Loading sales orders from database...</option>
              ) : orders.map((o) => (
                <option key={o.sales_order_id} value={o.sales_order_id}>
                  {o.sales_order_id} — {o.product_name} ({o.order_quantity?.toLocaleString()} units)
                </option>
              ))}
            </select>
          </div>

          <button
            className="btn-sky"
            style={{ padding: '0.75rem 1.5rem', minWidth: '200px' }}
            onClick={() => handleEvaluate(currentSOId)}
            disabled={loading || !currentSOId}
          >
            {loading ? 'Running ML Analysis...' : 'Re-Calculate ML Risk'}
          </button>
        </div>
      </div>

      {/* Loading Indicator */}
      {loading && (
        <div className="rent-card" style={{ textAlign: 'center', padding: '2.5rem 1.5rem', marginBottom: '1.5rem', background: '#F8FAFC', border: '1px solid var(--border-light)' }}>
          <div style={{ display: 'inline-block', width: '32px', height: '32px', border: '3px solid var(--sky-blue-light)', borderTop: '3px solid var(--sky-blue)', borderRadius: '50%', animation: 'spin 0.8s linear infinite', marginBottom: '1rem' }} />
          <style>{`@keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }`}</style>
          <div style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--black-primary)' }}>
            Running Pre-Trained XGBoost &amp; Graph Inference Engine for '{currentSOId}'...
          </div>
          <div style={{ fontSize: '0.85rem', marginTop: '0.4rem', color: 'var(--text-muted)' }}>
            Evaluating supplier lead times, stock allocations, and financial exposure models...
          </div>
        </div>
      )}

      {/* Risk Evaluation Error */}
      {!loading && riskError && (
        <div className="rent-card" style={{ marginBottom: '1.5rem', background: '#FEF2F2', border: '1px solid #FCA5A5', padding: '1.25rem' }}>
          <div style={{ fontWeight: 800, color: '#991B1B', marginBottom: '0.25rem' }}>
            ML Risk Evaluation Unavailable
          </div>
          <div style={{ fontSize: '0.88rem', color: '#7F1D1D' }}>
            Could not reach the risk evaluation service for '{currentSOId}'. Try Re-Calculate ML Risk, or check the backend connection.
          </div>
        </div>
      )}

      {/* Risk Gauge */}
      {!loading && !riskError && risk && (
        <RiskGauge
          riskScore={riskScore}
          riskLevel={riskLevel}
          delayDays={delayDays}
          rootCause={rootCause}
          revenueAtRisk={revenueAtRisk}
        />
      )}

      {/* Financial Revenue & Net Profit Summary Card */}
      <div className="rent-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1.25rem' }}>
          <h3 style={{ fontSize: '1.25rem', fontWeight: 900, color: 'var(--black-primary)', margin: 0 }}>
            Financial Revenue & Net Profit Summary for '{currentSOId}' ({prodName})
          </h3>

          {/* How It's Calculated — collapsed behind a tag, expands in place on click */}
          <div style={{ position: 'relative' }}>
            <button
              type="button"
              onClick={() => setShowDelayFormula(v => !v)}
              style={{
                background: showDelayFormula ? '#0F172A' : '#F1F5F9',
                color: showDelayFormula ? '#FFFFFF' : '#0F172A',
                border: '1px solid #E2E8F0',
                borderRadius: '9999px',
                padding: '0.4rem 0.9rem',
                fontSize: '0.76rem',
                fontWeight: 700,
                cursor: 'pointer',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.4rem',
                whiteSpace: 'nowrap'
              }}
            >
              How It's Calculated
              <span style={{ fontSize: '0.65rem' }}>{showDelayFormula ? '▲' : '▼'}</span>
            </button>

            {showDelayFormula && (
              <div style={{
                position: 'absolute', top: 'calc(100% + 8px)', right: 0, zIndex: 10,
                background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '8px',
                padding: '0.65rem 0.9rem', width: '360px', maxWidth: '80vw',
                boxShadow: '0 12px 28px -8px rgba(15, 23, 42, 0.2)'
              }}>
                <div style={{ fontFamily: 'Consolas, Monaco, monospace', lineHeight: 1.6, fontSize: '0.77rem', color: '#0F172A', fontWeight: 600 }}>
                  Net Profit = Total Sales Revenue − Full BOM Raw Material Cost<br />
                  Overall Risk = 40% Supply Risk + 30% Production Risk + 30% Business Impact<br />
                  Delay Days = From live supply chain graph root-cause analysis<br />
                  Revenue at Risk = Total Sales Revenue × (Delay Days ÷ 30 Days)
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Financial KPI Cards */}
        <div className="grid-metrics" style={{ marginBottom: delayDays > 0 ? '1.25rem' : '0' }}>
          {/* Total Sales Revenue */}
          <div style={{ background: '#FFFFFF', padding: '1.25rem', borderRadius: '14px', border: '1px solid #E2E8F0' }}>
            <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#64748B', textTransform: 'uppercase' }}>
              Total Sales Revenue
            </div>
            <div style={{ fontSize: '1.8rem', fontWeight: 900, color: '#0F172A', marginTop: '0.35rem' }}>
              {formatAmount(totalRevenue)}
            </div>
            <div style={{ fontSize: '0.8rem', fontWeight: 600, color: '#64748B', marginTop: '0.2rem' }}>
              {qty.toLocaleString()} units @ {formatAmount(unitPrice)}/unit selling price
            </div>
          </div>

          {/* Full BOM Raw Material Cost */}
          <div style={{ background: '#FFFFFF', padding: '1.25rem', borderRadius: '14px', border: '1px solid #E2E8F0' }}>
            <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#64748B', textTransform: 'uppercase' }}>
              Full BOM Raw Material Cost
            </div>
            <div style={{ fontSize: '1.8rem', fontWeight: 900, color: '#0F172A', marginTop: '0.35rem' }}>
              {formatAmount(totalBomCost)}
            </div>
            <div style={{ fontSize: '0.8rem', fontWeight: 600, color: '#64748B', marginTop: '0.2rem' }}>
              {bomLoading
                ? 'Loading live BOM & supplier pricing...'
                : numComponents === 0
                ? 'No BOM defined for this product'
                : !hasFullBomPricing
                ? `${numComponents} raw material components (supplier pricing unavailable for some items)`
                : `${formatAmount(bomCostPerUnit)}/unit (${numComponents} raw material components) × ${qty.toLocaleString()} units`}
            </div>
          </div>

          {/* Net Factory Profit */}
          <div style={{ background: '#FFFFFF', padding: '1.25rem', borderRadius: '14px', border: '1px solid #E2E8F0' }}>
            <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#64748B', textTransform: 'uppercase' }}>
              Projected Net Factory Profit
            </div>
            <div style={{ fontSize: '1.8rem', fontWeight: 900, color: '#0F172A', marginTop: '0.35rem' }}>
              {formatAmount(netProfit)}
            </div>
            <div style={{ fontSize: '0.8rem', fontWeight: 600, color: '#64748B', marginTop: '0.2rem' }}>
              {marginPct != null ? `${Math.round(Number(marginPct))}% Profit Margin` : 'Margin unavailable'}
            </div>
          </div>
        </div>

        {/* Revenue at Risk Card */}
        {delayDays > 0 && (
          <div style={{ background: '#FFFFFF', padding: '1.1rem 1.25rem', borderRadius: '12px', border: '1px solid #E2E8F0', marginTop: '1.25rem' }}>
            <div style={{ fontSize: '0.8rem', fontWeight: 700, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.03em' }}>
              REVENUE AT RISK DUE TO {delayDays}-DAY DELAY
            </div>
            <div style={{ fontSize: '1.8rem', fontWeight: 900, color: '#0F172A', marginTop: '0.2rem' }}>
              {formatAmount(totalRevenue != null ? totalRevenue * (delayDays / 30) : null)}
            </div>
            <div style={{ fontSize: '0.82rem', color: '#64748B', fontWeight: 600, marginTop: '0.15rem' }}>
              Estimated monthly revenue impact from {delayDays}-day procurement delay
            </div>
          </div>
        )}
      </div>

      {/* ML & Financial Formulas Info Modal */}
      {showInfoModal && (
        <div className="modal-overlay" style={{ zIndex: 1400 }} onClick={() => setShowInfoModal(false)}>
          <div
            className="modal-card"
            style={{
              maxWidth: '650px',
              width: '92vw',
              padding: '1.6rem 1.8rem',
              maxHeight: '90vh',
              overflowY: 'auto',
              borderRadius: '16px',
              background: '#FFFFFF',
              border: '1px solid #E2E8F0',
              boxShadow: '0 25px 50px -12px rgba(15, 23, 42, 0.25)'
            }}
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal Header */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1.25rem', paddingBottom: '0.85rem', borderBottom: '1px solid #F1F5F9' }}>
              <div>
                <h3 style={{ fontSize: '1.3rem', fontWeight: 900, color: '#0F172A', margin: 0, letterSpacing: '-0.01em' }}>
                  ML Risk & Financial Analytics Guide
                </h3>
                <span style={{ fontSize: '0.83rem', color: '#64748B', display: 'inline-block', marginTop: '0.2rem' }}>
                  Model Benchmarks, Target Variables & Formulas
                </span>
              </div>
              <button
                type="button"
                onClick={() => setShowInfoModal(false)}
                style={{
                  background: 'none',
                  border: 'none',
                  fontSize: '1.35rem',
                  cursor: 'pointer',
                  fontWeight: 800,
                  color: '#64748B',
                  lineHeight: 1,
                  padding: '0.1rem 0.4rem',
                  borderRadius: '6px'
                }}
              >
                &times;
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.15rem' }}>

              {/* 1. Financial Profit & Margin Formula */}
              <div style={{ background: '#ECFDF5', padding: '1.1rem 1.25rem', borderRadius: '12px', border: '1px solid #A7F3D0' }}>
                <div style={{ fontSize: '0.82rem', fontWeight: 900, color: '#065F46', textTransform: 'uppercase', letterSpacing: '0.04em', marginBottom: '0.6rem' }}>
                  1. FINANCIAL PROFIT & MARGIN FORMULA
                </div>
                <div style={{
                  fontSize: '0.82rem',
                  fontWeight: 800,
                  color: '#047857',
                  fontFamily: 'Consolas, Monaco, monospace',
                  lineHeight: 1.7,
                  background: '#DCFCE7',
                  padding: '0.75rem 1rem',
                  borderRadius: '8px',
                  border: '1px solid #BBF7D0'
                }}>
                  Total Revenue = Quantity × Unit Selling Price<br />
                  BOM Material Cost = Quantity × ∑(Component Unit Cost × Required Qty)<br />
                  Net Profit = Total Revenue − BOM Material Cost<br />
                  Margin % = (Net Profit ÷ Total Revenue) × 100<br />
                  Overall Risk = 40% Supply Risk + 30% Production Risk + 30% Business Impact<br />
                  Delay Days = From live supply chain graph root-cause analysis<br />
                  Revenue at Risk = Total Revenue × (Delay Days ÷ 30 Days)
                </div>
              </div>

              {/* 2. ML Machine Learning Models */}
              <div style={{ background: '#F8FAFC', padding: '1.1rem 1.25rem', borderRadius: '12px', border: '1px solid #E2E8F0' }}>
                <div style={{ fontSize: '0.82rem', fontWeight: 900, color: '#0F172A', textTransform: 'uppercase', letterSpacing: '0.04em', marginBottom: '0.6rem' }}>
                  2. ML MACHINE LEARNING MODELS
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.55rem' }}>
                  {[
                    { rank: '#1', name: 'XGBoost Classifier' },
                    { rank: '#2', name: 'Random Forest Classifier' },
                    { rank: '#3', name: 'Extra Trees Classifier' },
                    { rank: '#4', name: 'Gradient Boosting' },
                    { rank: '#5', name: 'Decision Tree' },
                    { rank: '#6', name: 'Logistic Regression' }
                  ].map((m) => (
                    <div
                      key={m.name}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.55rem',
                        background: '#FFFFFF',
                        padding: '0.55rem 0.85rem',
                        borderRadius: '8px',
                        border: '1px solid #E2E8F0',
                        fontSize: '0.82rem'
                      }}
                    >
                      <span style={{ fontSize: '0.78rem', fontWeight: 900, color: '#64748B' }}>{m.rank}</span>
                      <strong style={{ color: '#0F172A', fontWeight: 800 }}>{m.name}</strong>
                    </div>
                  ))}
                </div>
              </div>

              {/* 3. How Risk Score (0-100) is Calculated */}
              <div style={{ background: '#EFF6FF', padding: '1rem 1.15rem', borderRadius: '12px', border: '1px solid #BFDBFE' }}>
                <div style={{ fontSize: '0.83rem', fontWeight: 900, color: '#1E40AF', textTransform: 'uppercase', letterSpacing: '0.04em', marginBottom: '0.4rem' }}>
                  3. HOW THE RISK SCORE (0 - 100) IS CALCULATED
                </div>
                <div style={{ fontSize: '0.81rem', color: '#1E3A8A', marginBottom: '0.55rem', fontWeight: 600 }}>
                  The risk score measures 3 simple factors:
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem', fontSize: '0.81rem', color: '#1E293B' }}>
                  <div style={{ background: '#FFFFFF', padding: '0.5rem 0.8rem', borderRadius: '6px', border: '1px solid #DBEAFE' }}>
                    <b>1. Supply Risk (40% Weight)</b> — Purchase order coverage and supplier delay/counter-proposal signals. An order with a real material shortage and zero purchase orders issued scores high here, not low.
                  </div>
                  <div style={{ background: '#FFFFFF', padding: '0.5rem 0.8rem', borderRadius: '6px', border: '1px solid #DBEAFE' }}>
                    <b>2. Production Risk (30% Weight)</b> — Warehouse material shortages and supply chain bottlenecks.
                  </div>
                  <div style={{ background: '#FFFFFF', padding: '0.5rem 0.8rem', borderRadius: '6px', border: '1px solid #DBEAFE' }}>
                    <b>3. Business Impact (30% Weight)</b> — Revenue at risk from the projected delivery delay.
                  </div>
                </div>
              </div>

              {/* 4. Supplier Risk & 5. Production Risk Grid */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>

                {/* Supplier Risk Card */}
                <div style={{ background: '#F0F9FF', padding: '1.1rem 1.25rem', borderRadius: '12px', border: '1px solid #BAE6FD' }}>
                  <div style={{ fontSize: '0.82rem', fontWeight: 900, color: '#0369A1', textTransform: 'uppercase', letterSpacing: '0.04em', marginBottom: '0.5rem' }}>
                    4. SUPPLIER RISK FACTORS
                  </div>
                  <ul style={{ margin: 0, paddingLeft: '1.15rem', fontSize: '0.8rem', color: '#0F172A', fontWeight: 600, lineHeight: 1.6 }}>
                    <li>No Purchase Order Issued for a Real Shortage</li>
                    <li>Late Deliveries</li>
                    <li>Defective Materials</li>
                    <li>Distance and Port Delays</li>
                    <li>Full Capacity Exceeded</li>
                  </ul>
                </div>

                {/* Production Risk Card */}
                <div style={{ background: '#F5F3FF', padding: '1.1rem 1.25rem', borderRadius: '12px', border: '1px solid #DDD6FE' }}>
                  <div style={{ fontSize: '0.82rem', fontWeight: 900, color: '#6D28D9', textTransform: 'uppercase', letterSpacing: '0.04em', marginBottom: '0.5rem' }}>
                    5. PRODUCTION RISK FACTORS
                  </div>
                  <ul style={{ margin: 0, paddingLeft: '1.15rem', fontSize: '0.8rem', color: '#0F172A', fontWeight: 600, lineHeight: 1.6 }}>
                    <li>Material Shortage</li>
                    <li>Schedule Delays</li>
                    <li>High Defect Rate</li>
                    <li>Factory Capacity Overload</li>
                  </ul>
                </div>

              </div>

            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default RiskPage;
