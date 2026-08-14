import React, { useEffect, useState } from 'react';
import { getSuppliers, getSupplierMaterials, updateSupplier } from '../services/mripService';

const SuppliersPage = () => {
  const [suppliers, setSuppliers] = useState([]);
  const [materialsBySupplierId, setMaterialsBySupplierId] = useState({});
  const [loading, setLoading] = useState(true);
  const [supStatusFilter, setSupStatusFilter] = useState('All');
  const [showInfoModal, setShowInfoModal] = useState(false);
  const [supSearchQuery, setSupSearchQuery] = useState('');
  const [supCurrentPage, setSupCurrentPage] = useState(1);
  const [selectedSupplierModal, setSelectedSupplierModal] = useState(null);
  const [statusUpdateMsg, setStatusUpdateMsg] = useState('');

  const [supPageSize, setSupPageSize] = useState(10);

  const fetchSuppliersData = () => {
    setLoading(true);
    Promise.all([
      getSuppliers().catch(() => []),
      getSupplierMaterials().catch(() => [])
    ]).then(([supplierData, materialData]) => {
      setSuppliers(Array.isArray(supplierData) ? supplierData : []);
      const grouped = {};
      (Array.isArray(materialData) ? materialData : []).forEach(m => {
        if (!grouped[m.supplier_id]) grouped[m.supplier_id] = [];
        grouped[m.supplier_id].push(m);
      });
      setMaterialsBySupplierId(grouped);
    }).finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchSuppliersData();
    const handleOpenInfo = () => setShowInfoModal(true);
    window.addEventListener('mrip-open-suppliers-info', handleOpenInfo);
    return () => window.removeEventListener('mrip-open-suppliers-info', handleOpenInfo);
  }, []);

  // Toggle a supplier between Active and Suspended via the real PUT /suppliers/{id} endpoint
  const handleToggleStatus = async (supplierId, currentStatus) => {
    const nextStatus = currentStatus === 'Suspended' ? 'Active' : 'Suspended';
    try {
      await updateSupplier(supplierId, { status: nextStatus });
      setSuppliers(prev => prev.map(s => s.supplier_id === supplierId ? { ...s, status: nextStatus } : s));
      if (selectedSupplierModal?.supplier_id === supplierId) {
        setSelectedSupplierModal(prev => prev ? { ...prev, status: nextStatus } : null);
      }
      setStatusUpdateMsg(`Supplier ${supplierId} status updated to ${nextStatus}.`);
      setTimeout(() => setStatusUpdateMsg(''), 5000);
    } catch (err) {
      console.error('Error updating supplier status:', err);
    }
  };

  // Real per-supplier stats derived from the live supplier-material catalog
  const getSupplierStatusDetails = (s) => {
    const materials = materialsBySupplierId[s.supplier_id] || [];
    const totalCapacity = materials.reduce((sum, m) => sum + (m.maximum_capacity || 0), 0);
    const isPreferred = s.status === 'Active' && s.trust_score >= 95;
    const dynamicStatus = s.status === 'Suspended' ? 'Suspended' : isPreferred ? 'Preferred' : 'Active';
    const badgeClass = s.status === 'Suspended' ? 'tag-danger' : isPreferred ? 'tag-success' : 'tag-sky';
    return { materials, totalCapacity, dynamicStatus, badgeClass };
  };

  const filteredSuppliers = suppliers.filter((s) => {
    const { dynamicStatus, materials } = getSupplierStatusDetails(s);
    let matchesStatus = true;
    if (supStatusFilter !== 'All') {
      matchesStatus = dynamicStatus === supStatusFilter || s.status === supStatusFilter;
    }

    const q = supSearchQuery.toLowerCase();
    const matchesQuery =
      !supSearchQuery ||
      s.supplier_id?.toLowerCase().includes(q) ||
      s.supplier_name?.toLowerCase().includes(q) ||
      (s.city && s.city.toLowerCase().includes(q)) ||
      (s.country && s.country.toLowerCase().includes(q)) ||
      materials.some(m => m.material_name?.toLowerCase().includes(q) || m.material_id?.toLowerCase().includes(q));

    return matchesStatus && matchesQuery;
  });

  const totalSupPages = Math.max(1, Math.ceil(filteredSuppliers.length / supPageSize));
  const startSupIndex = (supCurrentPage - 1) * supPageSize;
  const paginatedSuppliers = filteredSuppliers.slice(startSupIndex, startSupIndex + supPageSize);

  return (
    <div>
      {/* Status Update Banner */}
      {statusUpdateMsg && (
        <div style={{ background: '#ECFDF5', border: '1px solid #10B981', color: '#065F46', padding: '0.85rem 1.2rem', borderRadius: '10px', fontWeight: 800, fontSize: '0.9rem', marginBottom: '1.25rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span>{statusUpdateMsg}</span>
          <button
            type="button"
            onClick={() => setStatusUpdateMsg('')}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              width: '28px',
              height: '28px',
              lineHeight: 1,
              background: 'none',
              border: 'none',
              color: '#065F46',
              cursor: 'pointer',
              fontSize: '1.25rem',
              fontWeight: 800,
              padding: 0
            }}
          >
            &times;
          </button>
        </div>
      )}

      {/* Directory Card */}
      <div className="rent-card">
        <div style={{ marginBottom: '1rem' }}>
          <h3 style={{ fontSize: '1.25rem', fontWeight: 900, color: 'var(--black-primary)' }}>
            Suppliers Directory ({filteredSuppliers.length})
          </h3>
        </div>

        <div className="filter-bar-gray">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flex: 1 }}>
            <span className="material-symbols-outlined" style={{ fontSize: '18px', color: '#9CA3AF' }}>search</span>
            <input
              type="text"
              className="filter-input-gray"
              placeholder="Filter by Keywords..."
              value={supSearchQuery}
              onChange={(e) => { setSupSearchQuery(e.target.value); setSupCurrentPage(1); }}
            />
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <span style={{ fontSize: '0.82rem', color: '#6B7280' }}>Status:</span>
              <select
                className="filter-select-gray"
                value={supStatusFilter}
                onChange={(e) => { setSupStatusFilter(e.target.value); setSupCurrentPage(1); }}
              >
                <option value="All">All ({suppliers.length})</option>
                <option value="Preferred">Preferred ({suppliers.filter(s => getSupplierStatusDetails(s).dynamicStatus === 'Preferred' || s.status === 'Preferred').length})</option>
                <option value="Active">Active ({suppliers.filter(s => getSupplierStatusDetails(s).dynamicStatus === 'Active' || s.status === 'Active').length})</option>
                <option value="Suspended">Suspended ({suppliers.filter(s => getSupplierStatusDetails(s).dynamicStatus === 'Suspended' || s.status === 'Suspended').length})</option>
              </select>
            </div>

            {(supSearchQuery || supStatusFilter !== 'All') && (
              <button
                type="button"
                onClick={() => { setSupSearchQuery(''); setSupStatusFilter('All'); setSupCurrentPage(1); }}
                title="Clear Filters"
                style={{ background: 'transparent', border: 'none', color: '#9CA3AF', cursor: 'pointer', fontSize: '1.1rem', padding: 0 }}
              >
                ×
              </button>
            )}
          </div>
        </div>

        <div className="table-wrapper" style={{ margin: 0, borderTop: '1px solid #E5E7EB', borderBottom: '1px solid #E5E7EB', borderLeft: 'none', borderRight: 'none', borderRadius: 0, overflowX: 'auto' }}>
          <table className="grid-table" style={{ width: '100%', minWidth: '900px' }}>
            <thead>
              <tr>
                <th style={{ position: 'sticky', left: 0, zIndex: 3, background: '#F9FAFB', paddingLeft: '1.25rem', minWidth: '110px' }}>SUPPLIER ID</th>
                <th style={{ position: 'sticky', left: '110px', zIndex: 3, background: '#F9FAFB', minWidth: '190px', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>SUPPLIER NAME</th>
                <th style={{ minWidth: '110px' }}>TRUST SCORE</th>
                <th style={{ minWidth: '110px' }}>STATUS</th>
                <th style={{ minWidth: '150px' }}>LOCATION</th>
                <th style={{ position: 'sticky', right: 0, zIndex: 3, background: '#F9FAFB', paddingRight: '1.25rem', textAlign: 'center', minWidth: '120px', boxShadow: '-3px 0 6px -2px rgba(0,0,0,0.08)' }}>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan="6" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)', fontSize: '13px' }}>
                    Loading suppliers...
                  </td>
                </tr>
              ) : paginatedSuppliers.length === 0 ? (
                <tr>
                  <td colSpan="6" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)', fontSize: '13px' }}>
                    No suppliers found matching '{supSearchQuery}' ({supStatusFilter}).
                  </td>
                </tr>
              ) : (
                paginatedSuppliers.map((s) => {
                  const { dynamicStatus, badgeClass } = getSupplierStatusDetails(s);

                  return (
                    <tr key={s.supplier_id} style={{ background: '#FFFFFF' }}>
                      <td style={{ position: 'sticky', left: 0, zIndex: 2, background: '#FFFFFF', paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                        <code className="tag-code" style={{ background: '#F1F5F9', border: '1px solid #E2E8F0', color: '#334155' }}>
                          {s.supplier_id}
                        </code>
                      </td>
                      <td style={{ position: 'sticky', left: '110px', zIndex: 2, background: '#FFFFFF', fontSize: '13px', fontWeight: 600, color: '#0F172A', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                        <button
                          type="button"
                          onClick={() => setSelectedSupplierModal(s)}
                          title="View Details"
                          style={{
                            background: 'none', border: 'none', padding: 0, cursor: 'pointer',
                            color: '#2563EB', fontSize: '13px', fontWeight: 600,
                            textDecoration: 'underline', textUnderlineOffset: '2px'
                          }}
                        >
                          {s.supplier_name}
                        </button>
                      </td>
                      <td style={{ fontSize: '13px', fontWeight: 700, color: s.trust_score >= 95 ? 'var(--status-success)' : '#0F172A' }}>
                        {s.trust_score?.toFixed(1)}%
                      </td>
                      <td>
                        <span className={`tag-badge ${badgeClass}`} style={{ fontSize: '0.74rem', fontWeight: 600 }}>
                          {dynamicStatus}
                        </span>
                      </td>
                      <td style={{ fontSize: '13px', color: '#64748B', fontWeight: 500 }}>
                        {s.city ? `${s.city}, ${s.country}` : s.country || '—'}
                      </td>
                      <td style={{ position: 'sticky', right: 0, zIndex: 2, background: '#FFFFFF', paddingRight: '1.25rem', textAlign: 'center', boxShadow: '-3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                        <button
                          type="button"
                          style={{
                            background: s.status === 'Suspended' ? '#10B981' : '#FEE2E2',
                            color: s.status === 'Suspended' ? 'white' : '#DC2626',
                            border: 'none', padding: '0.35rem 0.75rem', borderRadius: '6px',
                            fontSize: '0.76rem', fontWeight: 800, cursor: 'pointer'
                          }}
                          onClick={() => handleToggleStatus(s.supplier_id, s.status)}
                          title={s.status === 'Suspended' ? 'Reactivate supplier' : 'Suspend supplier'}
                        >
                          {s.status === 'Suspended' ? 'Reactivate' : 'Suspend'}
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {filteredSuppliers.length > 0 && (
          <div style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginTop: '1.25rem',
            paddingTop: '1rem',
            borderTop: '1px solid #E5E7EB',
            flexWrap: 'wrap',
            gap: '1rem',
            fontSize: '0.85rem',
            color: '#6B7280'
          }}>
            <div>
              Showing <strong>{startSupIndex + 1}–{Math.min(startSupIndex + supPageSize, filteredSuppliers.length)}</strong> of <strong>{filteredSuppliers.length}</strong> row(s) selected.
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#374151', fontWeight: 600 }}>
                <span>Rows per page</span>
                <select
                  value={supPageSize}
                  onChange={(e) => {
                    setSupPageSize(Number(e.target.value));
                    setSupCurrentPage(1);
                  }}
                  style={{
                    padding: '0.3rem 0.6rem',
                    borderRadius: '8px',
                    border: '1px solid #E5E7EB',
                    background: '#FFFFFF',
                    color: '#111827',
                    fontSize: '0.82rem',
                    fontWeight: 600,
                    cursor: 'pointer',
                    outline: 'none'
                  }}
                >
                  <option value={5}>5</option>
                  <option value={10}>10</option>
                  <option value={20}>20</option>
                  <option value={50}>50</option>
                </select>
              </div>

              <div style={{ color: '#111827', fontWeight: 600, fontSize: '0.85rem' }}>
                Page {supCurrentPage} of {totalSupPages}
              </div>

              <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                <button
                  type="button"
                  disabled={supCurrentPage === 1}
                  onClick={() => setSupCurrentPage(1)}
                  title="First Page"
                  style={{
                    width: '32px',
                    height: '32px',
                    borderRadius: '8px',
                    border: '1px solid #E5E7EB',
                    background: supCurrentPage === 1 ? '#F9FAFB' : '#FFFFFF',
                    color: supCurrentPage === 1 ? '#D1D5DB' : '#374151',
                    cursor: supCurrentPage === 1 ? 'not-allowed' : 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: 700,
                    fontSize: '0.8rem'
                  }}
                >
                  «
                </button>

                <button
                  type="button"
                  disabled={supCurrentPage === 1}
                  onClick={() => setSupCurrentPage((prev) => Math.max(1, prev - 1))}
                  title="Previous Page"
                  style={{
                    width: '32px',
                    height: '32px',
                    borderRadius: '8px',
                    border: '1px solid #E5E7EB',
                    background: supCurrentPage === 1 ? '#F9FAFB' : '#FFFFFF',
                    color: supCurrentPage === 1 ? '#D1D5DB' : '#374151',
                    cursor: supCurrentPage === 1 ? 'not-allowed' : 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: 700,
                    fontSize: '0.85rem'
                  }}
                >
                  ‹
                </button>

                <button
                  type="button"
                  disabled={supCurrentPage === totalSupPages}
                  onClick={() => setSupCurrentPage((prev) => Math.min(totalSupPages, prev + 1))}
                  title="Next Page"
                  style={{
                    width: '32px',
                    height: '32px',
                    borderRadius: '8px',
                    border: '1px solid #E5E7EB',
                    background: supCurrentPage === totalSupPages ? '#F9FAFB' : '#FFFFFF',
                    color: supCurrentPage === totalSupPages ? '#D1D5DB' : '#374151',
                    cursor: supCurrentPage === totalSupPages ? 'not-allowed' : 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: 700,
                    fontSize: '0.85rem'
                  }}
                >
                  ›
                </button>

                <button
                  type="button"
                  disabled={supCurrentPage === totalSupPages}
                  onClick={() => setSupCurrentPage(totalSupPages)}
                  title="Last Page"
                  style={{
                    width: '32px',
                    height: '32px',
                    borderRadius: '8px',
                    border: '1px solid #E5E7EB',
                    background: supCurrentPage === totalSupPages ? '#F9FAFB' : '#FFFFFF',
                    color: supCurrentPage === totalSupPages ? '#D1D5DB' : '#374151',
                    cursor: supCurrentPage === totalSupPages ? 'not-allowed' : 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: 700,
                    fontSize: '0.85rem'
                  }}
                >
                  »
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Supplier Details Centered Modal */}
      {selectedSupplierModal && (() => {
        const s = selectedSupplierModal;
        const { dynamicStatus, badgeClass, materials, totalCapacity } = getSupplierStatusDetails(s);

        return (
          <div className="modal-overlay" style={{ zIndex: 1200 }} onClick={() => setSelectedSupplierModal(null)}>
            <div className="modal-card" style={{ maxWidth: '540px', padding: '1.5rem' }} onClick={(e) => e.stopPropagation()}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', borderBottom: '1px solid var(--border-light)', paddingBottom: '0.75rem' }}>
                <h3 style={{ fontSize: '1.25rem', fontWeight: 900, color: 'var(--black-primary)', margin: 0 }}>
                  {s.supplier_name} ({s.supplier_id})
                </h3>
                <button
                  type="button"
                  style={{ background: 'none', border: 'none', fontSize: '1.4rem', cursor: 'pointer', fontWeight: 800, color: 'var(--text-muted)', lineHeight: 1 }}
                  onClick={() => setSelectedSupplierModal(null)}
                >
                  &times;
                </button>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', fontSize: '0.88rem', color: 'var(--black-primary)', marginBottom: '1.25rem' }}>
                <div><strong>Trust Rating:</strong> <span style={{ color: 'var(--status-success)', fontWeight: 800 }}>{s.trust_score}%</span></div>
                <div><strong>Total Monthly Capacity:</strong> {totalCapacity > 0 ? `${totalCapacity.toLocaleString()} units` : 'Not on file'}</div>
                <div>
                  <strong>Operational Status:</strong>{' '}
                  <span className={`tag-badge ${badgeClass}`} style={{ fontSize: '0.78rem', marginLeft: '0.3rem' }}>
                    {dynamicStatus}
                  </span>
                </div>
                <div><strong>Location:</strong> {s.city ? `${s.city}, ${s.country}` : (s.country || 'Not on file')}</div>
                <div><strong>Email Contact:</strong> {s.email || 'Not on file'}</div>
                <div><strong>Phone:</strong> {s.phone_number || 'Not on file'}</div>
                <div><strong>Order History:</strong> {s.total_orders ?? 0} total, {s.completed_orders ?? 0} completed, {s.rejected_orders ?? 0} rejected, {s.counter_proposals ?? 0} counter-proposed</div>
                <div>
                  <strong>Supplying Materials:</strong>{' '}
                  {materials.length === 0 ? 'Not on file' : materials.map(m => m.material_name).join(', ')}
                </div>
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.6rem', alignItems: 'center' }}>
                <button
                  type="button"
                  style={{
                    background: s.status === 'Suspended' ? '#10B981' : '#FEE2E2',
                    color: s.status === 'Suspended' ? 'white' : '#DC2626',
                    border: 'none', padding: '0.5rem 1.25rem', borderRadius: '8px',
                    fontSize: '0.88rem', fontWeight: 800, cursor: 'pointer'
                  }}
                  onClick={() => handleToggleStatus(s.supplier_id, s.status)}
                >
                  {s.status === 'Suspended' ? 'Reactivate Supplier' : 'Suspend Supplier'}
                </button>
                <button
                  className="btn-sky"
                  style={{ padding: '0.5rem 1.35rem', fontSize: '0.88rem', fontWeight: 800 }}
                  onClick={() => setSelectedSupplierModal(null)}
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        );
      })()}
      {/* Supplier Directory Info Modal */}
      {showInfoModal && (
        <div className="modal-overlay" style={{ zIndex: 1300 }} onClick={() => setShowInfoModal(false)}>
          <div className="modal-card" style={{ maxWidth: '520px', padding: '1.5rem' }} onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', borderBottom: '1px solid var(--border-light)', paddingBottom: '0.75rem' }}>
              <h3 style={{ fontSize: '1.25rem', fontWeight: 900, color: 'var(--black-primary)', margin: 0 }}>
                Suppliers Directory Guide
              </h3>
              <button
                type="button"
                onClick={() => setShowInfoModal(false)}
                style={{ background: 'none', border: 'none', fontSize: '1.4rem', cursor: 'pointer', fontWeight: 800, color: 'var(--text-muted)', lineHeight: 1 }}
              >
                &times;
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem', fontSize: '0.86rem' }}>
              <div style={{ background: '#F0FDF4', padding: '0.85rem 1rem', borderRadius: '8px', border: '1px solid #86EFAC' }}>
                <strong style={{ color: '#065F46', fontSize: '0.9rem' }}>Supplier Trust Score:</strong>
                <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#065F46', marginTop: '0.35rem', fontFamily: 'monospace', lineHeight: 1.6 }}>
                  Promise-Keeping (40%) = 100 × (1 − counter-proposal rate)<br />
                  Quality (35%) = 100 × (1 − rejection rate)<br />
                  Reliability (15%) = 100 × completed orders ÷ total orders<br />
                  Compliance (10%) = 100 if Active, 0 if Suspended
                </div>
                <div style={{ fontSize: '0.78rem', color: '#065F46', marginTop: '0.35rem', fontWeight: 600 }}>
                  A new supplier with no order history yet starts at 100. Rate-based, so it can't ceiling at 100 just from a large volume of successful orders.
                </div>
              </div>

              <div style={{ background: 'var(--bg-card-muted)', padding: '0.85rem 1rem', borderRadius: '8px', border: '1px solid var(--border-light)' }}>
                <strong style={{ color: 'var(--black-primary)', fontSize: '0.9rem' }}>Vendor Status Definitions:</strong>
                <ul style={{ margin: '0.35rem 0 0 0', paddingLeft: '1.2rem', color: 'var(--black-primary)', lineHeight: 1.5, fontSize: '0.8rem' }}>
                  <li><strong>Preferred:</strong> Active status with a Trust Score &ge; 95%.</li>
                  <li><strong>Active:</strong> Qualified vendor in good standing.</li>
                  <li><strong>Suspended:</strong> Manually suspended by an admin; not eligible for new POs.</li>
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

export default SuppliersPage;
