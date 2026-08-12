import React, { useEffect, useState } from 'react';
import { getInventory, getMaterials } from '../services/mripService';

const BADGE_CLASS_BY_STATUS = {
  'Critical Stock': 'tag-danger',
  'Low Stock': 'tag-warning',
  'Normal': 'tag-success'
};

// Compact aggregate figures (14,389 -> 14.4K) so the summary cards stay
// readable as warehouse totals grow — Indian Lakh/Crore tiers included
// alongside K/M since amounts here are Indian-market unit counts.
const formatCompactNumber = (num) => {
  if (num == null) return '0';
  const abs = Math.abs(num);
  const trim = (n) => n.toFixed(1).replace(/\.0$/, '');
  if (abs >= 10000000) return `${trim(num / 10000000)}Cr`;
  if (abs >= 1000000) return `${trim(num / 1000000)}M`;
  if (abs >= 100000) return `${trim(num / 100000)}L`;
  if (abs >= 1000) return `${trim(num / 1000)}K`;
  return num.toLocaleString();
};

const InventoryPage = () => {
  const [materials, setMaterials] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [currentPage, setCurrentPage] = useState(1);
  const [showInfoModal, setShowInfoModal] = useState(false);
  const pageSize = 15; // Show 15 per page to reduce scrolling

  // Fetch live inventory (stock levels, reserved/available units, status) and the
  // material catalog (category, reorder level) and join them by material_id —
  // every figure here is server-computed, nothing is guessed client-side.
  const fetchInventoryData = () => {
    setLoading(true);
    Promise.all([
      getInventory().catch(() => []),
      getMaterials().catch(() => [])
    ]).then(([invData, matData]) => {
      const matById = new Map((Array.isArray(matData) ? matData : []).map(m => [m.material_id, m]));
      const merged = (Array.isArray(invData) ? invData : []).map((inv) => {
        const matInfo = matById.get(inv.material_id) || {};
        return {
          materialId: inv.material_id,
          materialName: inv.material_name,
          category: matInfo.category || 'Uncategorized',
          currentStock: inv.current_stock,
          reservedStock: inv.reserved_stock,
          availableStock: inv.available_stock,
          status: inv.inventory_status,
          reorderLevel: matInfo.reorder_level ?? null,
          safetyStock: matInfo.safety_stock ?? null
        };
      });
      setMaterials(merged);
    }).finally(() => {
      setLoading(false);
    });
  };

  // Real stock-changing actions happen on other pages (placing a sales order
  // reserves stock, accepting/rejecting a PO reserves or receives it, issuing
  // a PO is the other half of that loop) — refetch whenever any of them fire
  // instead of only ever showing whatever was true at page-load time.
  useEffect(() => {
    fetchInventoryData();
    const handleRefresh = () => fetchInventoryData();
    const handleOpenInfo = () => setShowInfoModal(true);
    window.addEventListener('mrip-inventory-updated', handleRefresh);
    window.addEventListener('mrip-purchase-order-created', handleRefresh);
    window.addEventListener('mrip-sales-order-created', handleRefresh);
    window.addEventListener('mrip-open-inventory-info', handleOpenInfo);
    return () => {
      window.removeEventListener('mrip-inventory-updated', handleRefresh);
      window.removeEventListener('mrip-purchase-order-created', handleRefresh);
      window.removeEventListener('mrip-sales-order-created', handleRefresh);
      window.removeEventListener('mrip-open-inventory-info', handleOpenInfo);
    };
  }, []);

  // Filter by status tab and search input
  const filteredMaterials = materials.filter((item) => {
    let matchesStatus = statusFilter === 'All' || item.status === statusFilter;

    const q = searchQuery.toLowerCase().trim();
    const matchesQuery = !q ||
      item.materialId.toLowerCase().includes(q) ||
      item.materialName.toLowerCase().includes(q) ||
      item.category.toLowerCase().includes(q);

    return matchesStatus && matchesQuery;
  });

  const totalPages = Math.max(1, Math.ceil(filteredMaterials.length / pageSize));
  const startIndex = (currentPage - 1) * pageSize;
  const paginatedMaterials = filteredMaterials.slice(startIndex, startIndex + pageSize);

  // Overall summary KPIs — straight sums of real backend fields
  const totalItemsCount = materials.length;
  const totalCurrentStock = materials.reduce((sum, m) => sum + (m.currentStock || 0), 0);
  const totalReservedUnits = materials.reduce((sum, m) => sum + (m.reservedStock || 0), 0);
  const totalAvailableUnits = materials.reduce((sum, m) => sum + (m.availableStock || 0), 0);
  const lowStockCount = materials.filter(m => m.status === 'Low Stock' || m.status === 'Critical Stock').length;

  return (
    <div>
      {/* Summary KPI Cards — plain neutral cards, black text, short labels, fluid font sizes to prevent overflow */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>

        {/* Card 1: Total Materials */}
        <div className="rent-card" style={{ padding: '0.85rem 1rem' }}>
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
            MATERIALS
          </div>
          <div style={{ fontSize: 'clamp(1.1rem, 2.5vw, 1.6rem)', fontWeight: 900, color: 'var(--black-primary)', marginTop: '0.1rem', lineHeight: 1.1 }}>
            {totalItemsCount}
          </div>
          <div style={{ fontSize: '0.73rem', fontWeight: 600, color: 'var(--text-muted)', marginTop: '0.15rem' }}>
            In catalog
          </div>
        </div>

        {/* Card 2: Net Available Stock */}
        <div className="rent-card" style={{ padding: '0.85rem 1rem' }}>
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
            NET AVAILABLE
          </div>
          <div title={totalAvailableUnits.toLocaleString()} style={{ fontSize: 'clamp(1.1rem, 2.5vw, 1.6rem)', fontWeight: 900, color: 'var(--black-primary)', marginTop: '0.1rem', lineHeight: 1.1 }}>
            {formatCompactNumber(totalAvailableUnits)}
          </div>
          <div style={{ fontSize: '0.73rem', fontWeight: 600, color: 'var(--text-muted)', marginTop: '0.15rem' }}>
            units free for production
          </div>
        </div>

        {/* Card 3: Total Stock On Hand */}
        <div className="rent-card" style={{ padding: '0.85rem 1rem' }}>
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
            TOTAL ON HAND
          </div>
          <div title={totalCurrentStock.toLocaleString()} style={{ fontSize: 'clamp(1.1rem, 2.5vw, 1.6rem)', fontWeight: 900, color: 'var(--black-primary)', marginTop: '0.1rem', lineHeight: 1.1 }}>
            {formatCompactNumber(totalCurrentStock)}
          </div>
          <div style={{ fontSize: '0.73rem', fontWeight: 600, color: 'var(--text-muted)', marginTop: '0.15rem' }}>
            units across the warehouse
          </div>
        </div>

        {/* Card 4: Reserved / Low Stock */}
        <div className="rent-card" style={{ padding: '0.85rem 1rem' }}>
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
            RESERVED
          </div>
          <div title={totalReservedUnits.toLocaleString()} style={{ fontSize: 'clamp(1.1rem, 2.5vw, 1.6rem)', fontWeight: 900, color: 'var(--black-primary)', marginTop: '0.1rem', lineHeight: 1.1 }}>
            {formatCompactNumber(totalReservedUnits)}
          </div>
          <div style={{ fontSize: '0.73rem', fontWeight: 600, color: 'var(--text-muted)', marginTop: '0.15rem' }}>
            {lowStockCount} item{lowStockCount !== 1 ? 's' : ''} need action
          </div>
        </div>

      </div>

      {/* Raw Materials Directory Table */}
      <div className="rent-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.85rem' }}>
          <div>
            <h3 style={{ fontSize: '1.2rem', fontWeight: 900, color: 'var(--black-primary)' }}>
              Raw Materials Directory
            </h3>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Stock levels and order reservations
            </span>
          </div>

          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
            {/* Status Filter Tabs */}
            <div style={{ display: 'flex', background: 'var(--bg-card-muted)', padding: '0.2rem', borderRadius: '8px' }}>
              {['All', 'Normal', 'Low Stock', 'Critical Stock'].map((tab) => {
                const count = tab === 'All'
                  ? materials.length
                  : materials.filter(m => m.status === tab).length;
                return (
                  <button
                    key={tab}
                    type="button"
                    style={{
                      padding: '0.35rem 0.75rem', borderRadius: '6px', border: 'none', fontSize: '0.78rem',
                      fontWeight: 800, cursor: 'pointer',
                      background: statusFilter === tab ? 'var(--sky-blue)' : 'transparent',
                      color: 'var(--black-primary)'
                    }}
                    onClick={() => { setStatusFilter(tab); setCurrentPage(1); }}
                  >
                    {tab} ({count})
                  </button>
                );
              })}
            </div>

            <input
              type="text"
              className="form-input"
              style={{ width: '220px', padding: '0.4rem 0.75rem', fontSize: '0.82rem' }}
              placeholder="Search ID, Name, Category..."
              value={searchQuery}
              onChange={(e) => { setSearchQuery(e.target.value); setCurrentPage(1); }}
            />
          </div>
        </div>

        <div className="table-wrapper" style={{ margin: 0, borderTop: '1px solid #E5E7EB', borderBottom: '1px solid #E5E7EB', borderLeft: 'none', borderRight: 'none', borderRadius: 0, overflowX: 'auto' }}>
          <table className="grid-table" style={{ width: '100%', minWidth: '900px' }}>
            <thead>
              <tr>
                <th style={{ position: 'sticky', left: 0, zIndex: 3, background: '#F9FAFB', paddingLeft: '1.25rem', minWidth: '120px' }}>MATERIAL ID</th>
                <th style={{ position: 'sticky', left: '120px', zIndex: 3, background: '#F9FAFB', minWidth: '170px', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>MATERIAL NAME</th>
                <th style={{ minWidth: '130px' }}>CATEGORY</th>
                <th style={{ minWidth: '120px' }}>CURRENT STOCK</th>
                <th style={{ minWidth: '140px' }}>RESERVED FOR ORDERS</th>
                <th style={{ minWidth: '120px' }}>NET FREE STOCK</th>
                <th style={{ minWidth: '120px' }}>REORDER LEVEL</th>
                <th style={{ minWidth: '120px' }}>STOCK STATUS</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan="8" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)', fontSize: '13px' }}>
                    Loading materials...
                  </td>
                </tr>
              ) : paginatedMaterials.length === 0 ? (
                <tr>
                  <td colSpan="8" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)', fontSize: '13px' }}>
                    No materials found for '{searchQuery}' ({statusFilter}).
                  </td>
                </tr>
              ) : (
                paginatedMaterials.map((item) => (
                  <tr key={item.materialId} style={{ background: '#FFFFFF' }}>
                    <td style={{ position: 'sticky', left: 0, zIndex: 2, background: '#FFFFFF', paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                      <code className="tag-code" style={{ background: '#F1F5F9', border: '1px solid #E2E8F0', color: '#334155' }}>
                        {item.materialId}
                      </code>
                    </td>
                    <td style={{ position: 'sticky', left: '120px', zIndex: 2, background: '#FFFFFF', fontSize: '13px', fontWeight: 600, color: '#0F172A', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                      {item.materialName}
                    </td>
                    <td style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}>{item.category}</td>
                    <td style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}>{(item.currentStock ?? 0).toLocaleString()} units</td>
                    <td style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}>{(item.reservedStock ?? 0).toLocaleString()} units</td>
                    <td style={{ fontSize: '13px', fontWeight: 700, color: '#0F172A' }}>
                      {(item.availableStock ?? 0).toLocaleString()} units
                    </td>
                    <td style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}>{item.reorderLevel != null ? `${item.reorderLevel.toLocaleString()} units` : 'N/A'}</td>
                    <td>
                      <span className={`tag-badge ${BADGE_CLASS_BY_STATUS[item.status] || 'tag-sky'}`} style={{ fontSize: '0.74rem', fontWeight: 600 }}>{item.status}</span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid var(--border-light)' }}>
            <span style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
              Showing {startIndex + 1}–{Math.min(startIndex + pageSize, filteredMaterials.length)} of {filteredMaterials.length} materials
            </span>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button
                className="btn-dark"
                style={{ padding: '0.35rem 0.75rem', fontSize: '0.8rem' }}
                disabled={currentPage === 1}
                onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
              >
                Previous
              </button>
              <span style={{ padding: '0.35rem 0.75rem', fontSize: '0.82rem', fontWeight: 800, alignSelf: 'center' }}>
                Page {currentPage} of {totalPages}
              </span>
              <button
                className="btn-dark"
                style={{ padding: '0.35rem 0.75rem', fontSize: '0.8rem' }}
                disabled={currentPage === totalPages}
                onClick={() => setCurrentPage(prev => Math.min(totalPages, prev + 1))}
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Info Modal — Inventory Metric Definitions */}
      {showInfoModal && (
        <div className="modal-overlay" style={{ zIndex: 1000 }}>
          <div className="modal-card" style={{ maxWidth: '520px', padding: '1.5rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <h3 style={{ fontSize: '1.25rem', fontWeight: 900, color: 'var(--black-primary)', margin: 0 }}>
                Inventory Metric Definitions
              </h3>
              <button
                onClick={() => setShowInfoModal(false)}
                style={{ background: 'none', border: 'none', fontSize: '1.4rem', cursor: 'pointer', color: 'var(--text-muted)', lineHeight: 1 }}
              >
                ×
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem', fontSize: '0.86rem' }}>
              <div style={{ background: '#F0FDF4', padding: '0.75rem 1rem', borderRadius: '8px', border: '1px solid #86EFAC' }}>
                <strong style={{ color: '#065F46', fontSize: '0.9rem' }}>Net Free Stock:</strong>
                <div style={{ fontSize: '1.05rem', fontWeight: 900, color: '#065F46', marginTop: '0.2rem', fontFamily: 'monospace' }}>
                  Net Free Stock = Current Stock − Reserved for Orders
                </div>
                <p style={{ margin: '0.25rem 0 0 0', fontSize: '0.78rem', color: '#065F46' }}>
                  Units that are physically available and not committed to any active Purchase Order allocation.
                </p>
              </div>

              <div style={{ background: 'var(--bg-card-muted)', padding: '0.75rem 1rem', borderRadius: '8px', border: '1px solid var(--border-light)' }}>
                <strong style={{ color: 'var(--black-primary)', fontSize: '0.9rem' }}>Metric Definitions:</strong>
                <ul style={{ margin: '0.35rem 0 0 0', paddingLeft: '1.2rem', lineHeight: '1.7', color: 'var(--text-main)' }}>
                  <li><strong>Current Stock:</strong> Total physical units currently in the warehouse.</li>
                  <li><strong>Reserved for Orders:</strong> Units automatically set aside for a sales order's Bill of Materials the moment it's placed and stock is available — this happens directly from warehouse stock, independent of and prior to any purchase order.</li>
                  <li><strong>Reorder Level:</strong> Threshold below which this material should be restocked.</li>
                  <li><strong>Stock Status:</strong> Critical Stock / Low Stock / Normal, computed by the backend from current stock levels.</li>
                </ul>
              </div>
            </div>

            <div style={{ marginTop: '1.25rem', textAlign: 'right' }}>
              <button
                className="btn-sky"
                style={{ padding: '0.45rem 1.25rem', fontSize: '0.85rem', fontWeight: 800 }}
                onClick={() => setShowInfoModal(false)}
              >
                Got It
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default InventoryPage;
