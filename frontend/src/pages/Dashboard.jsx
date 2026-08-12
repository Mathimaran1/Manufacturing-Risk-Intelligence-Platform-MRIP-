import React, { useEffect, useRef, useState } from 'react';
import { getDashboardSummary, getExecutiveKPIs, getDashboardCharts, getSalesOrders, getPurchaseOrders, getSuppliers, calculateMLRisk } from '../services/mripService';

// Validated categorical pair (blue/orange) — passes CVD + normal-vision separation checks
const CHART_COLOR_SO = '#2a78d6';
const CHART_COLOR_PO = '#eb6834';

// Reserved status colors (match the app's existing tag-badge conventions) — never
// reused for plain series data, only for actual state (risk level / stock health)
const RISK_LEVEL_ORDER = ['Critical', 'High', 'Medium', 'Low'];
const RISK_COLORS = { Critical: '#7F1D1D', High: '#DC2626', Medium: '#B45309', Low: '#059669' };
const INVENTORY_STATUS_ORDER = ['Critical Stock', 'Low Stock', 'Normal'];
const INVENTORY_COLORS = { 'Critical Stock': '#DC2626', 'Low Stock': '#B45309', 'Normal': '#059669' };

// Round a value up to a "nice" axis maximum — a finer step ladder than plain
// 1/2/5/10 so the plotted line actually fills the chart instead of leaving a
// large empty band between the highest point and the top of the axis.
const niceCeil = (value) => {
  if (!value || value <= 0) return 10;
  const exponent = Math.floor(Math.log10(value));
  const magnitude = Math.pow(10, exponent);
  const residual = value / magnitude;
  const steps = [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10];
  const niceResidual = steps.find(s => residual <= s) ?? 10;
  return niceResidual * magnitude;
};

// Compact K/L/Cr number formatting so large aggregate figures stay readable
// as the dataset grows — no-ops (plain toLocaleString) below 1,000.
const formatCompact = (num) => {
  const abs = Math.abs(num);
  const trim = (n) => n.toFixed(1).replace(/\.0$/, '');
  if (abs >= 10000000) return `${trim(num / 10000000)}Cr`;
  if (abs >= 1000000) return `${trim(num / 1000000)}M`;
  if (abs >= 100000) return `${trim(num / 100000)}L`;
  if (abs >= 1000) return `${trim(num / 1000)}K`;
  return num.toLocaleString();
};

const MONTH_LABELS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

// Every distinct calendar year that appears in either order list's real order_date —
// drives the year filter, so it only ever offers years that actually have data
const getAvailableYears = (salesOrders, purchaseOrders) => {
  const years = new Set();
  [...(salesOrders || []), ...(purchaseOrders || [])].forEach(o => {
    const d = new Date(o.order_date);
    if (!isNaN(d.getTime())) years.add(d.getFullYear());
  });
  return [...years].sort((a, b) => b - a);
};

// Full Jan–Dec real order counts for one calendar year, from each order's own order_date
const buildYearlyTrend = (salesOrders, purchaseOrders, year) => {
  const soByMonth = Array(12).fill(0);
  const poByMonth = Array(12).fill(0);

  (salesOrders || []).forEach(o => {
    const d = new Date(o.order_date);
    if (!isNaN(d.getTime()) && d.getFullYear() === year) soByMonth[d.getMonth()] += 1;
  });
  (purchaseOrders || []).forEach(p => {
    const d = new Date(p.order_date);
    if (!isNaN(d.getTime()) && d.getFullYear() === year) poByMonth[d.getMonth()] += 1;
  });

  return MONTH_LABELS.map((label, i) => ({
    key: `${year}-${String(i + 1).padStart(2, '0')}`,
    label,
    so: soByMonth[i],
    po: poByMonth[i]
  }));
};

const Dashboard = () => {
  // ── 1. Component State Variables — null until real data actually arrives ───
  const [totalProducts, setTotalProducts]       = useState(null);
  const [totalMaterials, setTotalMaterials]     = useState(null);
  const [totalSuppliers, setTotalSuppliers]     = useState(null);
  const [totalPOs, setTotalPOs]                 = useState(null);
  const [totalSalesOrders, setTotalSalesOrders] = useState(null);
  const [overallRisk, setOverallRisk]           = useState(null);
  const [revenueAtRisk, setRevenueAtRisk]       = useState(null);
  const [delayedOrders, setDelayedOrders]       = useState(null);
  const [recentOrders, setRecentOrders]         = useState([]);
  const [riskByOrderId, setRiskByOrderId]       = useState({});
  const [allSalesOrders, setAllSalesOrders]     = useState([]);
  const [allPurchaseOrders, setAllPurchaseOrders] = useState([]);
  const [availableYears, setAvailableYears]     = useState([]);
  const [selectedYear, setSelectedYear]         = useState(null);
  const [monthlyTrend, setMonthlyTrend]         = useState([]);
  const [trendLoading, setTrendLoading]         = useState(true);
  const [hoverIdx, setHoverIdx]                 = useState(null);
  const svgRef = useRef(null);
  const chartContainerRef = useRef(null);
  const [chartWidth, setChartWidth] = useState(700);
  const [riskDistribution, setRiskDistribution] = useState(null);
  const [inventoryStatus, setInventoryStatus]   = useState(null);
  const [chartsLoading, setChartsLoading]       = useState(true);

  // ── 2. Data Fetching Effect ────────────────────────────────────────────────
  useEffect(() => {
    // Listener for real-time sales order creation event
    const handleNewOrderCreated = (e) => {
      setTotalSalesOrders(prev => (prev || 0) + 1);
      const newOrder = e.detail;
      if (newOrder && newOrder.sales_order_id) {
        setRecentOrders(prev => [newOrder, ...prev.filter(o => o.sales_order_id !== newOrder.sales_order_id)].slice(0, 5));
      }
    };
    window.addEventListener('mrip-sales-order-created', handleNewOrderCreated);

    // Fetch dashboard overview summary from backend
    getDashboardSummary()
      .then((data) => {
        if (!data) return;
        if (data.total_products != null)        setTotalProducts(data.total_products);
        if (data.total_materials != null)       setTotalMaterials(data.total_materials);
        if (data.total_suppliers != null)       setTotalSuppliers(data.total_suppliers);
        if (data.total_purchase_orders != null) setTotalPOs(data.total_purchase_orders);
        if (data.total_sales_orders != null)    setTotalSalesOrders(data.total_sales_orders);
        if (data.revenue_at_risk != null)       setRevenueAtRisk(data.revenue_at_risk);
      })
      .catch(() => {});

    // Fetch live sales & purchase orders — feeds the recent-orders table, the
    // delayed-order count, and the year filter + monthly trend chart (from order_date)
    setTrendLoading(true);
    Promise.all([
      getSalesOrders().catch(() => []),
      getPurchaseOrders().catch(() => [])
    ]).then(([orders, pos]) => {
      if (Array.isArray(orders) && orders.length > 0) {
        setTotalSalesOrders(orders.length);
        setRecentOrders(orders.slice(0, 5));
      }
      if (Array.isArray(pos) && pos.length > 0) {
        setTotalPOs(pos.length);
        const delayed = pos.filter(po => ['Counter Proposal', 'Counter Proposed', 'Delayed', 'Overdue'].includes(po.status)).length;
        setDelayedOrders(delayed);
      }
      setAllSalesOrders(orders || []);
      setAllPurchaseOrders(pos || []);
      const years = getAvailableYears(orders, pos);
      setAvailableYears(years);
      setSelectedYear(prev => prev ?? years[0] ?? new Date().getFullYear());
      setTrendLoading(false);
    });

    // Fetch total suppliers count
    getSuppliers()
      .then((suppliers) => {
        if (Array.isArray(suppliers) && suppliers.length > 0) setTotalSuppliers(suppliers.length);
      })
      .catch(() => {});

    // Fetch real risk-level & inventory-status distributions for the two donut/bar charts
    setChartsLoading(true);
    getDashboardCharts()
      .then((data) => {
        if (!data) return;
        setRiskDistribution(data.risk_distribution || {});
        setInventoryStatus(data.inventory_status || {});
      })
      .finally(() => setChartsLoading(false));

    // Fetch ML risk KPIs
    getExecutiveKPIs()
      .then((kpis) => {
        if (!kpis) return;
        if (kpis.average_risk_score != null) setOverallRisk(kpis.average_risk_score);
        const revAtRisk = kpis.avg_revenue_at_risk ?? kpis.revenue_at_risk;
        if (revAtRisk != null) setRevenueAtRisk(revAtRisk);
      })
      .catch(() => {});

    return () => window.removeEventListener('mrip-sales-order-created', handleNewOrderCreated);
  }, []);

  // Fetch real ML risk evaluations for the orders shown in the operational flow table
  useEffect(() => {
    if (recentOrders.length === 0) return;
    let cancelled = false;
    Promise.all(recentOrders.map(so =>
      calculateMLRisk(so.sales_order_id)
        .then(r => [so.sales_order_id, r])
        .catch(() => [so.sales_order_id, null])
    )).then(results => {
      if (cancelled) return;
      setRiskByOrderId(Object.fromEntries(results));
    });
    return () => { cancelled = true; };
  }, [recentOrders]);

  // Rebuild the Jan–Dec trend whenever the selected year or the underlying order data changes
  useEffect(() => {
    if (selectedYear == null) return;
    setMonthlyTrend(buildYearlyTrend(allSalesOrders, allPurchaseOrders, selectedYear));
  }, [allSalesOrders, allPurchaseOrders, selectedYear]);

  // Track the chart container's real pixel width so the SVG viewBox always
  // matches its actual aspect ratio — otherwise the default viewBox (a fixed
  // 700x220 ratio) gets letterboxed by the browser on a wider card, leaving
  // empty space on both sides instead of filling it.
  useEffect(() => {
    if (!chartContainerRef.current) return;
    const el = chartContainerRef.current;
    const observer = new ResizeObserver((entries) => {
      const w = entries[0]?.contentRect?.width;
      if (w) setChartWidth(w);
    });
    observer.observe(el);
    setChartWidth(el.clientWidth || 700);
    return () => observer.disconnect();
  }, []);

  // ── 3. Number Formatting Helpers ──────────────────────────────────────────
  const fmtNum   = (val) => val != null ? formatCompact(Number(val)) : '—';
  const fmtMoney = (val) => val != null ? `$${formatCompact(Math.round(Number(val)))}` : '—';
  const fmtRisk  = (val) => val != null ? `${Math.round(Number(val))} / 100` : '—';

  // ── 4. Trend Chart Geometry — real per-month order counts, scaled to fit ─
  const chartX0 = 90, chartX1 = chartWidth - 60, chartYTop = 20, chartYBase = 180;
  const trendMax = niceCeil(Math.max(1, ...monthlyTrend.flatMap(t => [t.so, t.po])));
  const xForIndex = (i) => monthlyTrend.length <= 1
    ? (chartX0 + chartX1) / 2
    : chartX0 + i * (chartX1 - chartX0) / (monthlyTrend.length - 1);
  const yForValue = (v) => chartYBase - (v / trendMax) * (chartYBase - chartYTop);

  const chartPoints = monthlyTrend.map((t, i) => ({
    x: xForIndex(i), ySo: yForValue(t.so), yPo: yForValue(t.po), ...t
  }));
  const pathFor = (key) => chartPoints.length === 0 ? '' : 'M ' + chartPoints.map(p => `${p.x},${key === 'so' ? p.ySo : p.yPo}`).join(' L ');
  const areaFor = (key) => {
    if (chartPoints.length === 0) return '';
    const first = chartPoints[0], last = chartPoints[chartPoints.length - 1];
    return `${pathFor(key)} L ${last.x},${chartYBase} L ${first.x},${chartYBase} Z`;
  };
  const gridSteps = [0, 0.25, 0.5, 0.75, 1].map(f => Math.round(trendMax * f));
  const visibleSoSum = chartPoints.reduce((s, p) => s + p.so, 0);
  const visiblePoSum = chartPoints.reduce((s, p) => s + p.po, 0);

  const handleChartMouseMove = (e) => {
    if (!svgRef.current || chartPoints.length === 0) return;
    const pt = svgRef.current.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    const ctm = svgRef.current.getScreenCTM();
    if (!ctm) return;
    const svgP = pt.matrixTransform(ctm.inverse());
    let nearest = 0, minDist = Infinity;
    chartPoints.forEach((p, i) => {
      const d = Math.abs(p.x - svgP.x);
      if (d < minDist) { minDist = d; nearest = i; }
    });
    setHoverIdx(nearest);
  };

  // ── 5. Risk Level Distribution Donut — real counts from GET /dashboard/charts ─
  const riskTotal = riskDistribution ? Object.values(riskDistribution).reduce((s, v) => s + (v || 0), 0) : 0;
  const donutR = 62, donutStroke = 26, donutGapPx = 3;
  const donutCircumference = 2 * Math.PI * donutR;
  let riskCumulative = 0;
  const riskSegments = RISK_LEVEL_ORDER.map((level) => {
    const value = riskDistribution?.[level] || 0;
    const frac = riskTotal > 0 ? value / riskTotal : 0;
    const startPx = riskCumulative * donutCircumference + (value > 0 ? donutGapPx / 2 : 0);
    const endPx = (riskCumulative + frac) * donutCircumference - (value > 0 ? donutGapPx / 2 : 0);
    riskCumulative += frac;
    return { level, value, frac, visibleLen: Math.max(0, endPx - startPx), dashoffset: -startPx, color: RISK_COLORS[level] };
  });

  // ── 6. Inventory Health Bar Chart — real counts from GET /dashboard/charts ─
  const inventoryTotal = inventoryStatus ? Object.values(inventoryStatus).reduce((s, v) => s + (v || 0), 0) : 0;
  const inventoryMax = Math.max(1, ...INVENTORY_STATUS_ORDER.map(s => inventoryStatus?.[s] || 0));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      
      {/* ── Top Bar: 5 Metric Cards in a Single Row (Suppliers, Products, Risk Score, Avg Revenue at Risk, Pending Action) ── */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '0.85rem' }}>
        
        {/* Card 1 — Suppliers */}
        <div
          className="rent-card"
          style={{
            padding: '10px 12px',
            borderRadius: '12px',
            background: '#FFFFFF',
            border: '1px solid #E2E8F0',
            borderTop: '3px solid #6366F1',
            boxShadow: '0 2px 6px rgba(15, 23, 42, 0.03)',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            minHeight: '85px'
          }}
        >
          <div style={{ fontSize: '0.7rem', letterSpacing: '0.04em', fontWeight: 600, color: '#64748B', textTransform: 'uppercase' }}>SUPPLIERS</div>
          <div style={{ fontSize: '1.45rem', fontWeight: 600, color: '#0F172A', lineHeight: 1.1, margin: '0.15rem 0 0.05rem', letterSpacing: '-0.02em' }}>
            {fmtNum(totalSuppliers)}
          </div>
          <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 600 }}>Pre-qualified vendors</div>
        </div>

        {/* Card 2 — Products */}
        <div
          className="rent-card"
          style={{
            padding: '10px 12px',
            borderRadius: '12px',
            background: '#FFFFFF',
            border: '1px solid #E2E8F0',
            borderTop: '3px solid #0284C7',
            boxShadow: '0 2px 6px rgba(15, 23, 42, 0.03)',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            minHeight: '85px'
          }}
        >
          <div style={{ fontSize: '0.7rem', letterSpacing: '0.04em', fontWeight: 600, color: '#64748B', textTransform: 'uppercase' }}>PRODUCTS</div>
          <div style={{ fontSize: '1.45rem', fontWeight: 600, color: '#0F172A', lineHeight: 1.1, margin: '0.15rem 0 0.05rem', letterSpacing: '-0.02em' }}>
            {fmtNum(totalProducts)}
          </div>
          <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 600 }}>Manufactured assemblies</div>
        </div>

        {/* Card 3 — Risk Score */}
        <div
          className="rent-card"
          style={{
            padding: '10px 12px',
            borderRadius: '12px',
            background: '#FFFFFF',
            border: '1px solid #E2E8F0',
            borderTop: '3px solid #D97706',
            boxShadow: '0 2px 6px rgba(15, 23, 42, 0.03)',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            minHeight: '85px'
          }}
        >
          <div style={{ fontSize: '0.7rem', letterSpacing: '0.04em', fontWeight: 600, color: '#64748B', textTransform: 'uppercase' }}>RISK SCORE</div>
          <div style={{ fontSize: '1.45rem', fontWeight: 600, color: (overallRisk > 30) ? '#D97706' : '#059669', lineHeight: 1.1, margin: '0.15rem 0 0.05rem', letterSpacing: '-0.02em' }}>
            {fmtRisk(overallRisk)}
          </div>
          <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 600 }}>ML enterprise index</div>
        </div>

        {/* Card 4 — Avg Revenue at Risk */}
        <div
          className="rent-card"
          style={{
            padding: '10px 12px',
            borderRadius: '12px',
            background: '#FFFFFF',
            border: '1px solid #E2E8F0',
            borderTop: '3px solid #0F172A',
            boxShadow: '0 2px 6px rgba(15, 23, 42, 0.03)',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            minHeight: '85px'
          }}
        >
          <div style={{ fontSize: '0.7rem', letterSpacing: '0.04em', fontWeight: 600, color: '#64748B', textTransform: 'uppercase' }}>AVG REVENUE AT RISK</div>
          <div style={{ fontSize: '1.45rem', fontWeight: 600, color: '#0F172A', lineHeight: 1.1, margin: '0.15rem 0 0.05rem', letterSpacing: '-0.02em' }}>
            {fmtMoney(revenueAtRisk)}
          </div>
          <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 600 }}>Per at-risk sales order</div>
        </div>

        {/* Card 5 — Pending Action */}
        <div
          className="rent-card"
          style={{
            padding: '10px 12px',
            borderRadius: '12px',
            background: '#FFFFFF',
            border: '1px solid #E2E8F0',
            borderTop: '3px solid #0284C7',
            boxShadow: '0 2px 6px rgba(15, 23, 42, 0.03)',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            minHeight: '85px'
          }}
        >
          <div style={{ fontSize: '0.7rem', letterSpacing: '0.04em', fontWeight: 600, color: '#64748B', textTransform: 'uppercase' }}>PENDING ACTION</div>
          <div style={{ fontSize: '1.45rem', fontWeight: 600, color: (delayedOrders > 0) ? '#0284C7' : '#059669', lineHeight: 1.1, margin: '0.15rem 0 0.05rem', letterSpacing: '-0.02em' }}>
            {fmtNum(delayedOrders)}
          </div>
          <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 600 }}>Counter-proposals open</div>
        </div>

      </div>

      {/* ── Combined SO & PO Order Fulfillment Trend Graph Bento Card ── */}
      <div className="rent-card" style={{ background: '#FFFFFF', border: '1px solid #E2E8F0', borderRadius: '14px', padding: '1.25rem 1.4rem', boxShadow: '0 2px 6px rgba(15, 23, 42, 0.03)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.85rem' }}>
          <div>
            <h3 style={{ fontSize: '0.98rem', fontWeight: 700, color: '#0F172A', margin: 0, textTransform: 'uppercase', letterSpacing: '0.03em' }}>
              SALES & PURCHASE ORDERS FULFILLMENT TREND
            </h3>
            <span style={{ fontSize: '0.78rem', color: '#64748B', fontWeight: 600 }}>
              {chartPoints.length > 0
                ? `Jan – Dec ${selectedYear} — ${fmtNum(visibleSoSum)} SO / ${fmtNum(visiblePoSum)} PO this year`
                : "Real monthly order counts, computed from each order's own order date"}
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem', flexWrap: 'wrap' }}>
            {/* Year Filter — only ever lists years that actually have order data */}
            {availableYears.length > 0 && (
              <select
                value={selectedYear ?? ''}
                onChange={(e) => setSelectedYear(Number(e.target.value))}
                style={{
                  background: '#F8FAFC',
                  border: '1px solid #E2E8F0',
                  borderRadius: '8px',
                  padding: '0.35rem 0.6rem',
                  fontSize: '0.8rem',
                  fontWeight: 700,
                  color: '#0F172A',
                  cursor: 'pointer'
                }}
              >
                {availableYears.map(y => (
                  <option key={y} value={y}>{y}</option>
                ))}
              </select>
            )}

            {/* Legend — all-time totals (span every year, not just the one selected above) */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                <span style={{ width: '10px', height: '10px', borderRadius: '50%', background: CHART_COLOR_SO, display: 'inline-block' }}></span>
                <span style={{ fontSize: '0.8rem', fontWeight: 600, color: '#334155' }}>
                  Total SO (all-time): <strong style={{ color: CHART_COLOR_SO }}>{fmtNum(totalSalesOrders)}</strong>
                </span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                <span style={{ width: '10px', height: '10px', borderRadius: '50%', background: CHART_COLOR_PO, display: 'inline-block' }}></span>
                <span style={{ fontSize: '0.8rem', fontWeight: 600, color: '#334155' }}>
                  Total PO (all-time): <strong style={{ color: CHART_COLOR_PO }}>{fmtNum(totalPOs)}</strong>
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Combined SVG Line Chart — real per-month counts, dynamic Y scale, hover tooltip */}
        <div ref={chartContainerRef} style={{ width: '100%', height: '220px', position: 'relative' }}>
          {trendLoading ? (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: '#94A3B8', fontSize: '0.85rem', fontWeight: 600 }}>
              Loading order trend...
            </div>
          ) : chartPoints.length === 0 ? (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: '#94A3B8', fontSize: '0.85rem', fontWeight: 600 }}>
              No dated orders available to chart yet.
            </div>
          ) : (
            <svg
              ref={svgRef}
              viewBox={`0 0 ${chartWidth} 220`}
              style={{ width: '100%', height: '100%', overflow: 'visible', cursor: 'crosshair' }}
              onMouseMove={handleChartMouseMove}
              onMouseLeave={() => setHoverIdx(null)}
              role="img"
              aria-label="Sales and purchase order counts per month"
            >
              <defs>
                <linearGradient id="soComboGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={CHART_COLOR_SO} stopOpacity="0.22" />
                  <stop offset="100%" stopColor={CHART_COLOR_SO} stopOpacity="0.0" />
                </linearGradient>
                <linearGradient id="poComboGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={CHART_COLOR_PO} stopOpacity="0.18" />
                  <stop offset="100%" stopColor={CHART_COLOR_PO} stopOpacity="0.0" />
                </linearGradient>
              </defs>

              {/* Horizontal Gridlines & Y-Axis Scale Labels — dynamic scale from real data */}
              {gridSteps.map((val, i) => {
                const y = yForValue(val);
                return (
                  <React.Fragment key={val + '-' + i}>
                    <text x="35" y={y + 4} fill="#94A3B8" fontSize="11" fontWeight="600" textAnchor="end">{val.toLocaleString()}</text>
                    <line x1="45" y1={y} x2={chartWidth - 15} y2={y} stroke={i === 0 ? '#E2E8F0' : '#F1F5F9'} strokeWidth="1.5" strokeDasharray={i === 0 ? undefined : '4 4'} />
                  </React.Fragment>
                );
              })}

              {/* X-Axis Month Labels */}
              {chartPoints.map((p) => (
                <text key={p.key} x={p.x} y="205" fill="#64748B" fontSize="12" fontWeight="600" textAnchor="middle">{p.label}</text>
              ))}

              {/* Purchase Orders (PO) Trend Line & Gradient Area */}
              <path d={areaFor('po')} fill="url(#poComboGrad)" />
              <path d={pathFor('po')} fill="none" stroke={CHART_COLOR_PO} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
              {chartPoints.map((p, i) => (
                <circle key={p.key} cx={p.x} cy={p.yPo} r={i === chartPoints.length - 1 ? 5 : 4} fill={CHART_COLOR_PO} stroke="#FFFFFF" strokeWidth="2" />
              ))}

              {/* Sales Orders (SO) Trend Line & Gradient Area */}
              <path d={areaFor('so')} fill="url(#soComboGrad)" />
              <path d={pathFor('so')} fill="none" stroke={CHART_COLOR_SO} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
              {chartPoints.map((p, i) => (
                <circle key={p.key} cx={p.x} cy={p.ySo} r={i === chartPoints.length - 1 ? 5 : 4} fill={CHART_COLOR_SO} stroke="#FFFFFF" strokeWidth="2" />
              ))}

              {/* Hover Crosshair + Tooltip */}
              {hoverIdx != null && chartPoints[hoverIdx] && (() => {
                const p = chartPoints[hoverIdx];
                const boxW = 118, boxH = 54;
                const boxX = Math.min(Math.max(p.x - boxW / 2, chartX0 - 30), chartX1 - boxW + 30);
                return (
                  <g pointerEvents="none">
                    <line x1={p.x} y1={chartYTop} x2={p.x} y2={chartYBase} stroke="#CBD5E1" strokeWidth="1.5" strokeDasharray="3 3" />
                    <rect x={boxX} y="26" width={boxW} height={boxH} rx="8" fill="#0F172A" opacity="0.94" />
                    <text x={boxX + 12} y="43" fill="#FFFFFF" fontSize="11" fontWeight="700">{p.label}</text>
                    <circle cx={boxX + 14} cy="55" r="3.5" fill={CHART_COLOR_SO} />
                    <text x={boxX + 24} y="59" fill="#E2E8F0" fontSize="10.5" fontWeight="600">SO: {p.so.toLocaleString()}</text>
                    <circle cx={boxX + 14} cy="70" r="3.5" fill={CHART_COLOR_PO} />
                    <text x={boxX + 24} y="74" fill="#E2E8F0" fontSize="10.5" fontWeight="600">PO: {p.po.toLocaleString()}</text>
                  </g>
                );
              })()}
            </svg>
          )}
        </div>
      </div>

      {/* ── Risk Level Distribution (Donut) & Inventory Health (Bar) Row ── */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.25rem' }}>

        {/* Risk Level Distribution Donut */}
        <div className="rent-card" style={{ background: '#FFFFFF', border: '1px solid #E2E8F0', borderRadius: '14px', padding: '1.25rem 1.4rem', boxShadow: '0 2px 6px rgba(15, 23, 42, 0.03)' }}>
          <h3 style={{ fontSize: '0.98rem', fontWeight: 700, color: '#0F172A', margin: 0, textTransform: 'uppercase', letterSpacing: '0.03em' }}>
            Risk Level Distribution
          </h3>
          <span style={{ fontSize: '0.78rem', color: '#64748B', fontWeight: 600 }}>
            Live breakdown of every ML-evaluated sales order
          </span>

          {chartsLoading ? (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '200px', color: '#94A3B8', fontSize: '0.85rem', fontWeight: 600 }}>
              Loading risk distribution...
            </div>
          ) : riskTotal === 0 ? (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '200px', color: '#94A3B8', fontSize: '0.85rem', fontWeight: 600 }}>
              No risk assessments recorded yet.
            </div>
          ) : (
            <div style={{ display: 'flex', alignItems: 'center', gap: '1.75rem', marginTop: '0.75rem', flexWrap: 'wrap' }}>
              <svg viewBox="0 0 160 160" width="160" height="160" style={{ flexShrink: 0 }} role="img" aria-label="Risk level distribution donut chart">
                <g transform="rotate(-90 80 80)">
                  <circle cx="80" cy="80" r={donutR} fill="none" stroke="#F1F5F9" strokeWidth={donutStroke} />
                  {riskSegments.filter(s => s.value > 0).map(seg => (
                    <circle
                      key={seg.level}
                      cx="80" cy="80" r={donutR}
                      fill="none"
                      stroke={seg.color}
                      strokeWidth={donutStroke}
                      strokeDasharray={`${seg.visibleLen} ${donutCircumference - seg.visibleLen}`}
                      strokeDashoffset={seg.dashoffset}
                      strokeLinecap="butt"
                    />
                  ))}
                </g>
                <text x="80" y="76" textAnchor="middle" fontSize="26" fontWeight="900" fill="#0F172A">{riskTotal}</text>
                <text x="80" y="96" textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#64748B">EVALUATED</text>
              </svg>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem', flex: 1, minWidth: '160px' }}>
                {riskSegments.filter(seg => seg.value > 0).map(seg => (
                  <div key={seg.level} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <span style={{ width: '10px', height: '10px', borderRadius: '3px', background: seg.color, display: 'inline-block', flexShrink: 0 }}></span>
                      <span style={{ fontSize: '0.82rem', fontWeight: 700, color: '#334155' }}>{seg.level} Risk</span>
                    </div>
                    <span style={{ fontSize: '0.82rem', fontWeight: 800, color: '#0F172A' }}>
                      {seg.value} <span style={{ color: '#94A3B8', fontWeight: 600 }}>({Math.round(seg.frac * 100)}%)</span>
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Inventory Health Bar Chart */}
        <div className="rent-card" style={{ background: '#FFFFFF', border: '1px solid #E2E8F0', borderRadius: '14px', padding: '1.25rem 1.4rem', boxShadow: '0 2px 6px rgba(15, 23, 42, 0.03)' }}>
          <h3 style={{ fontSize: '0.98rem', fontWeight: 700, color: '#0F172A', margin: 0, textTransform: 'uppercase', letterSpacing: '0.03em' }}>
            Inventory Health
          </h3>
          <span style={{ fontSize: '0.78rem', color: '#64748B', fontWeight: 600 }}>
            Live warehouse stock status across {fmtNum(inventoryTotal)} materials
          </span>

          {chartsLoading ? (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '200px', color: '#94A3B8', fontSize: '0.85rem', fontWeight: 600 }}>
              Loading inventory status...
            </div>
          ) : inventoryTotal === 0 ? (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '200px', color: '#94A3B8', fontSize: '0.85rem', fontWeight: 600 }}>
              No inventory records found.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem', marginTop: '1.35rem', justifyContent: 'center', minHeight: '160px' }}>
              {INVENTORY_STATUS_ORDER.map((status) => {
                const value = inventoryStatus?.[status] || 0;
                const pct = (value / inventoryMax) * 100;
                return (
                  <div key={status}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.3rem' }}>
                      <span style={{ fontSize: '0.82rem', fontWeight: 700, color: '#334155' }}>{status}</span>
                      <span style={{ fontSize: '0.82rem', fontWeight: 800, color: INVENTORY_COLORS[status] }}>{fmtNum(value)}</span>
                    </div>
                    <div style={{ background: '#F1F5F9', borderRadius: '6px', height: '12px', overflow: 'hidden' }}>
                      <div style={{ width: `${pct}%`, height: '100%', background: INVENTORY_COLORS[status], borderRadius: '6px', transition: 'width 0.3s ease' }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

      </div>

      {/* ── System Operational Flow Overview Bento Section ── */}
      <div className="rent-card" style={{ padding: '1.15rem 1.35rem', borderRadius: '14px', background: '#FFFFFF', border: '1px solid #E2E8F0', boxShadow: '0 2px 6px rgba(15, 23, 42, 0.03)' }}>
        <div style={{ marginBottom: '0.85rem' }}>
          <h3 style={{ fontSize: '1.05rem', fontWeight: 600, color: '#0F172A', margin: 0 }}>
            System Operational Flow & Active Order Overview
          </h3>
        </div>

        <div style={{ overflowX: 'auto', border: '1px solid #E2E8F0', borderRadius: '10px' }}>
          <table style={{ width: '100%', minWidth: '850px', borderCollapse: 'collapse', fontSize: '13px', textAlign: 'left' }}>
            <thead>
              <tr style={{ background: '#F8FAFC', borderBottom: '1px solid #E2E8F0', color: '#64748B', fontWeight: 700, fontSize: '0.74rem', letterSpacing: '0.04em' }}>
                <th style={{ position: 'sticky', left: 0, zIndex: 3, background: '#F8FAFC', padding: '0.6rem 0.85rem', minWidth: '100px', textTransform: 'uppercase' }}>SO ID</th>
                <th style={{ position: 'sticky', left: '100px', zIndex: 3, background: '#F8FAFC', padding: '0.6rem 0.85rem', minWidth: '160px', textTransform: 'uppercase', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>CUSTOMER NAME</th>
                <th style={{ padding: '0.6rem 0.85rem', minWidth: '180px', textTransform: 'uppercase' }}>PRODUCT ASSEMBLY</th>
                <th style={{ padding: '0.6rem 0.85rem', minWidth: '130px', textAlign: 'center', textTransform: 'uppercase' }}>ORDER QUANTITY</th>
                <th style={{ padding: '0.6rem 0.85rem', minWidth: '160px', textAlign: 'center', textTransform: 'uppercase' }}>ML RISK EVALUATION</th>
                <th style={{ position: 'sticky', right: 0, zIndex: 3, background: '#F8FAFC', padding: '0.6rem 0.85rem', minWidth: '140px', textAlign: 'right', textTransform: 'uppercase', boxShadow: '-3px 0 6px -2px rgba(0,0,0,0.08)' }}>STATUS</th>
              </tr>
            </thead>
            <tbody>
              {recentOrders.map((so) => {
                const risk = riskByOrderId[so.sales_order_id];
                const riskLevel = risk?.risk_level;
                const riskLabel = risk
                  ? `${riskLevel} Risk (${Math.round(risk.overall_risk)}%)`
                  : (so.sales_order_id in riskByOrderId ? 'Not Evaluated' : 'Evaluating...');
                const riskBadgeBg = riskLevel === 'Critical' || riskLevel === 'High' ? '#FEE2E2' : riskLevel === 'Medium' ? '#FEF3C7' : riskLevel === 'Low' ? '#DCFCE7' : '#F1F5F9';
                const riskBadgeCol = riskLevel === 'Critical' || riskLevel === 'High' ? '#DC2626' : riskLevel === 'Medium' ? '#B45309' : riskLevel === 'Low' ? '#15803D' : '#64748B';
                
                const rawStatus = so.status || 'Pending';
                const displayStatus = (rawStatus === 'Pending Supplier' || rawStatus === 'Created') ? 'Pending' : rawStatus;
                const isCompleted = displayStatus === 'Completed' || displayStatus === 'Delivered';
                const statusBg = isCompleted ? '#DCFCE7' : '#FEF3C7';
                const statusCol = isCompleted ? '#15803D' : '#B45309';

                return (
                  <tr key={so.sales_order_id} style={{ borderBottom: '1px solid #F1F5F9', background: '#FFFFFF' }}>
                    <td style={{ position: 'sticky', left: 0, zIndex: 2, background: '#FFFFFF', padding: '0.6rem 0.85rem', fontWeight: 600 }}>
                      <code style={{ background: '#F1F5F9', border: '1px solid #E2E8F0', padding: '0.15rem 0.45rem', borderRadius: '5px', fontSize: '13px', fontWeight: 600, color: '#334155' }}>
                        {so.sales_order_id}
                      </code>
                    </td>
                    <td style={{ position: 'sticky', left: '100px', zIndex: 2, background: '#FFFFFF', padding: '0.6rem 0.85rem', fontWeight: 600, color: '#0F172A', fontSize: '13px', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                      {so.customer_name || 'Enterprise Customer'}
                    </td>
                    <td style={{ padding: '0.6rem 0.85rem', color: '#334155', fontWeight: 600, fontSize: '13px' }}>
                      {so.product_name || 'Manufactured Item'}
                    </td>
                    <td style={{ padding: '0.6rem 0.85rem', textAlign: 'center', fontWeight: 600, color: '#0F172A', fontSize: '13px' }}>
                      {formatCompact(Number(so.order_quantity) || 0)}
                    </td>
                    <td style={{ padding: '0.6rem 0.85rem', textAlign: 'center' }}>
                      <span style={{ background: riskBadgeBg, color: riskBadgeCol, fontWeight: 600, padding: '0.15rem 0.55rem', borderRadius: '9999px', fontSize: '0.74rem' }}>
                        {riskLabel}
                      </span>
                    </td>
                    <td style={{ position: 'sticky', right: 0, zIndex: 2, background: '#FFFFFF', padding: '0.6rem 0.85rem', textAlign: 'right', boxShadow: '-3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                      <span style={{ background: statusBg, color: statusCol, fontWeight: 600, padding: '0.15rem 0.55rem', borderRadius: '9999px', fontSize: '0.74rem' }}>
                        {displayStatus}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

    </div>
  );
};

export default Dashboard;
