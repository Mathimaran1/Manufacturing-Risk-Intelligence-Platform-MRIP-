import React, { useState, useEffect } from 'react';
import { getBOMComponentsForProduct, getSupplierRecommendation } from '../services/mripService';

// Helper: Format Currency cleanly without unnecessary .00 decimals
const formatAmount = (val) => {
  if (val == null || isNaN(val)) return '$0';
  const num = Number(val);
  if (Number.isInteger(num) || num % 1 === 0) {
    return '$' + Math.round(num).toLocaleString('en-US');
  }
  return '$' + num.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 2 });
};

// Helper: Format Quantity/Number cleanly without .0
const formatQty = (val) => {
  if (val == null || isNaN(val)) return '0';
  const num = Number(val);
  if (Number.isInteger(num) || num % 1 === 0) {
    return Math.round(num).toString();
  }
  return num.toFixed(1);
};

// Helper: Format Compact Quantities with k, l, m
const formatCompactQty = (val) => {
  if (val == null || isNaN(val)) return '0';
  const num = Number(val);
  const abs = Math.abs(num);
  const sign = num < 0 ? '-' : '';
  if (abs >= 1000000) {
    return `${sign}${(abs / 1000000).toFixed(1).replace(/\.0$/, '')}m`;
  } else if (abs >= 100000) {
    return `${sign}${(abs / 100000).toFixed(1).replace(/\.0$/, '')}l`;
  } else if (abs >= 1000) {
    return `${sign}${(abs / 1000).toFixed(1).replace(/\.0$/, '')}k`;
  }
  return formatQty(num);
};

// Helper: Format Compact Currency with k, l, m
const formatCompactAmount = (val) => {
  if (val == null || isNaN(val)) return '$0';
  const num = Number(val);
  const abs = Math.abs(num);
  const sign = num < 0 ? '-' : '';
  if (abs >= 1000000) {
    return `${sign}$${(abs / 1000000).toFixed(1).replace(/\.0$/, '')}m`;
  } else if (abs >= 100000) {
    return `${sign}$${(abs / 100000).toFixed(1).replace(/\.0$/, '')}l`;
  } else if (abs >= 1000) {
    return `${sign}$${(abs / 1000).toFixed(1).replace(/\.0$/, '')}k`;
  }
  return formatAmount(num);
};

const BOMTable = ({
  productId,
  productName = '',
  orderQuantity = 10,
  orderStatus = '',
  unitPrice = null
}) => {
  const [bomComponents, setBomComponents] = useState([]);
  const [loading, setLoading] = useState(false);

  const isApprovedOrCompleted = orderStatus === 'Approved' || orderStatus === 'In Production' || orderStatus === 'Completed';

  useEffect(() => {
    if (!productId) {
      setBomComponents([]);
      return;
    }
    let cancelled = false;
    setLoading(true);
    getBOMComponentsForProduct(productId)
      .then(async (items) => {
        const enriched = await Promise.all((items || []).map(async (item) => {
          try {
            const rec = await getSupplierRecommendation(item.material_id, (item.quantity_required || 1) * orderQuantity);
            const top = rec?.recommendations?.[0];
            return { ...item, unit_cost: top?.unit_price ?? null, supplier_name: top?.supplier_name ?? null };
          } catch (_e) {
            return { ...item, unit_cost: null, supplier_name: null };
          }
        }));
        if (!cancelled) setBomComponents(enriched);
      })
      .catch(() => { if (!cancelled) setBomComponents([]); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [productId, orderQuantity]);

  const hasRevenue = unitPrice != null && unitPrice > 0;
  const totalSalesRevenue = hasRevenue ? orderQuantity * unitPrice : null;

  const processedBOMs = bomComponents.map((b) => {
    const qtyReq = b.quantity_required || 1;
    const totReq = qtyReq * orderQuantity;
    const itemTotalCost = b.unit_cost != null ? totReq * b.unit_cost : null;
    return { ...b, qtyReq, totReq, itemTotalCost };
  });

  const knownCosts = processedBOMs.filter(b => b.itemTotalCost != null);
  const totalMaterialCost = knownCosts.length > 0 ? knownCosts.reduce((acc, b) => acc + b.itemTotalCost, 0) : null;
  const netProfit = (hasRevenue && totalMaterialCost != null) ? totalSalesRevenue - totalMaterialCost : null;
  const profitMargin = (netProfit != null && totalSalesRevenue > 0) ? (netProfit / totalSalesRevenue) * 100 : null;

  return (
    <div className="rent-card" style={{ marginBottom: '1.5rem', marginTop: '1rem', padding: '1.25rem 1.4rem', borderRadius: '14px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
      {/* Clean Bill of Materials Title */}
      <div style={{ marginBottom: '1.1rem' }}>
        <h3 style={{ fontSize: '1.15rem', fontWeight: 900, color: '#0F172A', margin: 0, letterSpacing: '-0.01em' }}>
          Bill of Materials ({productName})
        </h3>
      </div>

      {/* Financial Summary Metric Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '1rem', marginBottom: '1.25rem' }}>
        {/* Sales Revenue */}
        <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '12px', padding: '10px 12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.45rem' }}>
            <span className="material-symbols-outlined" style={{ fontSize: '18px', color: '#64748B' }}>attach_money</span>
            <span style={{ fontSize: '0.74rem', fontWeight: 600, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.05em' }}>SALES REVENUE</span>
          </div>
          <div style={{ fontSize: '1.5rem', fontWeight: 600, color: '#111827', lineHeight: 1.2 }}>
            {totalSalesRevenue != null ? formatCompactAmount(totalSalesRevenue) : 'N/A'}
          </div>
        </div>

        {/* Total Material Cost */}
        <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '12px', padding: '10px 12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.45rem' }}>
            <span className="material-symbols-outlined" style={{ fontSize: '18px', color: '#64748B' }}>shopping_bag</span>
            <span style={{ fontSize: '0.74rem', fontWeight: 600, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.05em' }}>TOTAL MATERIAL COST</span>
          </div>
          <div style={{ fontSize: '1.5rem', fontWeight: 600, color: '#111827', lineHeight: 1.2 }}>
            {totalMaterialCost != null ? formatCompactAmount(totalMaterialCost) : 'N/A'}
          </div>
        </div>

        {/* Estimated Net Profit */}
        <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '12px', padding: '10px 12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.45rem' }}>
            <span className="material-symbols-outlined" style={{ fontSize: '18px', color: '#64748B' }}>trending_up</span>
            <span style={{ fontSize: '0.74rem', fontWeight: 600, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.05em' }}>ESTIMATED NET PROFIT</span>
          </div>
          <div style={{ fontSize: '1.5rem', fontWeight: 600, color: '#111827', lineHeight: 1.2 }}>
            {netProfit != null ? formatCompactAmount(netProfit) : 'N/A'}
          </div>
        </div>

        {/* Profit Margin */}
        <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '12px', padding: '10px 12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.45rem' }}>
            <span className="material-symbols-outlined" style={{ fontSize: '18px', color: '#64748B' }}>percent</span>
            <span style={{ fontSize: '0.74rem', fontWeight: 600, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.05em' }}>PROFIT MARGIN</span>
          </div>
          <div style={{ fontSize: '1.5rem', fontWeight: 600, color: '#111827', lineHeight: 1.2 }}>
            {profitMargin != null ? `${formatQty(profitMargin)}%` : 'N/A'}
          </div>
        </div>
      </div>

      {/* BOM Component Directory Table */}
      {loading ? (
        <div style={{ padding: '2rem', textAlign: 'center', color: '#64748B', fontSize: '0.9rem' }}>
          Loading Bill of Materials...
        </div>
      ) : processedBOMs.length === 0 ? (
        <div style={{ padding: '2rem', textAlign: 'center', color: '#64748B', fontSize: '0.9rem' }}>
          No Bill of Materials data available for this product.
        </div>
      ) : (
        <div className="table-wrapper" style={{ margin: 0, border: '1px solid #E5E7EB', borderRadius: '8px', overflowX: 'auto' }}>
          <table className="grid-table" style={{ width: '100%', minWidth: '850px' }}>
            <thead>
              <tr>
                <th style={{ position: 'sticky', left: 0, zIndex: 3, background: '#F9FAFB', paddingLeft: '1.25rem', minWidth: '160px' }}>MATERIAL NAME</th>
                <th style={{ minWidth: '110px' }}>MATERIAL ID</th>
                <th style={{ position: 'sticky', left: '160px', zIndex: 3, background: '#F9FAFB', minWidth: '170px', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>ALLOCATED SUPPLIER</th>
                <th style={{ textAlign: 'center', minWidth: '110px' }}>REQ / UNIT</th>
                <th style={{ textAlign: 'center', minWidth: '130px' }}>TOTAL ORDER REQ</th>
                <th style={{ textAlign: 'right', minWidth: '120px' }}>UNIT COST ($)</th>
                <th style={{ textAlign: 'right', minWidth: '120px' }}>TOTAL COST ($)</th>
                <th style={{ position: 'sticky', right: 0, zIndex: 3, background: '#F9FAFB', paddingRight: '1.25rem', textAlign: 'center', minWidth: '130px', boxShadow: '-3px 0 6px -2px rgba(0,0,0,0.08)' }}>STATUS</th>
              </tr>
            </thead>
            <tbody>
              {processedBOMs.map((item, idx) => (
                <tr key={item.bom_id || item.material_id || idx} style={{ background: '#FFFFFF' }}>
                  <td style={{ position: 'sticky', left: 0, zIndex: 2, background: '#FFFFFF', paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                    {item.material_name}
                  </td>
                  <td style={{ fontSize: '13px', fontWeight: 600 }}>
                    <code className="tag-code">
                      {item.material_id}
                    </code>
                  </td>
                  <td style={{ position: 'sticky', left: '160px', zIndex: 2, background: '#FFFFFF', fontSize: '13px', fontWeight: 600, color: '#374151', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                    {item.supplier_name || 'Unassigned'}
                  </td>
                  <td style={{ fontSize: '13px', fontWeight: 600, textAlign: 'center', color: '#374151' }}>
                    {formatCompactQty(item.qtyReq)}
                  </td>
                  <td style={{ fontSize: '13px', fontWeight: 600, textAlign: 'center', color: '#111827' }}>
                    {formatCompactQty(item.totReq)}
                  </td>
                  <td style={{ fontSize: '13px', fontWeight: 600, textAlign: 'right', color: '#475569' }}>
                    {item.unit_cost != null ? formatCompactAmount(item.unit_cost) : 'N/A'}
                  </td>
                  <td style={{ fontSize: '13px', fontWeight: 600, textAlign: 'right', color: '#111827' }}>
                    {item.itemTotalCost != null ? formatCompactAmount(item.itemTotalCost) : 'N/A'}
                  </td>
                  <td style={{ position: 'sticky', right: 0, zIndex: 2, background: '#FFFFFF', paddingRight: '1.25rem', textAlign: 'center', boxShadow: '-3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                    <span className={`tag-badge ${isApprovedOrCompleted ? 'tag-success' : 'tag-warning'}`} style={{ fontSize: '0.74rem', fontWeight: 600 }}>
                      {isApprovedOrCompleted ? 'Allocated' : 'Pending'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export default BOMTable;
