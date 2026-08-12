import React, { useEffect, useState } from 'react';
import { getPurchaseOrders, getSuppliers, getPurchaseOrderItems, adminApproveCounterProposal, adminRejectCounterProposal, adminCounterProposal } from '../services/mripService';
import AdminCounterReview from '../components/AdminCounterReview';
import PurchaseOrderModal from '../components/PurchaseOrderModal';

const ProcurementPage = ({ activeSOId, mode = 'registry_only' }) => {
  const [pos, setPos] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [itemsByPoId, setItemsByPoId] = useState({});
  const [loading, setLoading] = useState(true);
  const [showLegendModal, setShowLegendModal] = useState(false);
  const [statusFilter, setStatusFilter] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);

  // New PO Modal State
  const [isPOModalOpen, setIsPOModalOpen] = useState(false);

  const [pageSize, setPageSize] = useState(10);

  const fetchProcurementData = () => {
    setLoading(true);
    Promise.all([
      getPurchaseOrders().catch(() => []),
      getSuppliers().catch(() => [])
    ]).then(([poData, suppData]) => {
      const sorted = (Array.isArray(poData) ? [...poData] : []).sort((a, b) => {
        const numA = parseInt((a.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;
        const numB = parseInt((b.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;
        return numB - numA;
      });
      setPos(sorted);
      setSuppliers(Array.isArray(suppData) ? suppData : []);
    }).finally(() => {
      setLoading(false);
    });
  };

  useEffect(() => {
    fetchProcurementData();
    const handleNewPOCreated = () => {
      fetchProcurementData();
    };
    const handleOpenPOModal = () => setIsPOModalOpen(true);
    window.addEventListener('mrip-purchase-order-created', handleNewPOCreated);
    window.addEventListener('mrip-open-po-modal', handleOpenPOModal);
    return () => {
      window.removeEventListener('mrip-purchase-order-created', handleNewPOCreated);
      window.removeEventListener('mrip-open-po-modal', handleOpenPOModal);
    };
  }, []);

  // Filter Purchase Orders with Status Filters
  const filteredPOs = pos.filter((p) => {
    let matchesStatus = true;
    if (statusFilter === 'Accepted') {
      matchesStatus = p.status === 'Accepted';
    } else if (statusFilter === 'Pending') {
      matchesStatus = p.status === 'Pending' || p.status === 'Sent' || p.status === 'Counter Proposed';
    } else if (statusFilter === 'Rejected') {
      matchesStatus = p.status === 'Rejected';
    } else if (statusFilter === 'Delivered') {
      matchesStatus = p.status === 'Delivered' || p.status === 'Completed';
    }

    const query = searchQuery.toLowerCase();
    const matchesQuery =
      !searchQuery ||
      p.purchase_order_id?.toLowerCase().includes(query) ||
      p.sales_order_id?.toLowerCase().includes(query) ||
      p.supplier_name?.toLowerCase().includes(query);

    return matchesStatus && matchesQuery;
  });

  const totalPages = Math.max(1, Math.ceil(filteredPOs.length / pageSize));
  const startIndex = (currentPage - 1) * pageSize;
  const paginatedPOs = filteredPOs.slice(startIndex, startIndex + pageSize);
  const paginatedPoIdsKey = paginatedPOs.map(p => p.purchase_order_id).join(',');

  // Fetch real line-item quantity/price for the POs currently on screen
  useEffect(() => {
    const idsToFetch = paginatedPOs.map(p => p.purchase_order_id).filter(id => id && !(id in itemsByPoId));
    if (idsToFetch.length === 0) return;
    let cancelled = false;
    Promise.all(idsToFetch.map(id => getPurchaseOrderItems(id).then(items => [id, items])))
      .then(results => {
        if (cancelled) return;
        setItemsByPoId(prev => ({ ...prev, ...Object.fromEntries(results) }));
      });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [paginatedPoIdsKey]);

  const handleProposalAction = async (poId, action, customData = null) => {
    const targetPo = pos.find(p => p.purchase_order_id === poId);
    const soId = targetPo?.sales_order_id || poId;
    const supplierName = targetPo?.supplier_name || 'Supplier';

    if (action === 'counter') {
      await adminCounterProposal(poId, customData || {});
      await fetchProcurementData();

      window.dispatchEvent(new CustomEvent('mrip-system-notification', {
        detail: {
          title: `Counter Sent (${soId})`,
          message: `Revised terms sent to ${supplierName} for ${poId}.`,
          targetTab: 'procurement',
          targetLabel: 'View Purchase Orders →'
        }
      }));
    } else if (action === 'reject') {
      await adminRejectCounterProposal(poId);
      await fetchProcurementData();

      window.dispatchEvent(new CustomEvent('mrip-system-notification', {
        detail: {
          title: `PO Rejected (${soId})`,
          message: `Counter-proposal for ${poId} (${supplierName}) was rejected.`,
          targetTab: 'procurement',
          targetLabel: 'View Purchase Orders →'
        }
      }));

    } else if (action === 'approve') {
      await adminApproveCounterProposal(poId);
      await fetchProcurementData();

      window.dispatchEvent(new CustomEvent('mrip-system-notification', {
        detail: {
          title: `PO Accepted (${soId})`,
          message: `Counter-proposal for ${poId} (${supplierName}) was accepted.`,
          targetTab: 'procurement',
          targetLabel: 'View Purchase Orders →'
        }
      }));
    }
  };

  return (
    <div>
      {/* Centered Status Definitions Modal Card */}
      {showLegendModal && (
        <div className="modal-overlay" style={{ zIndex: 1400 }} onClick={() => setShowLegendModal(false)}>
          <div
            className="modal-card"
            style={{
              maxWidth: '520px',
              width: '92vw',
              padding: '1.5rem 1.6rem',
              borderRadius: '16px',
              background: '#FFFFFF',
              border: '1px solid #E2E8F0',
              boxShadow: '0 25px 50px -12px rgba(15, 23, 42, 0.25)'
            }}
            onClick={(e) => e.stopPropagation()}
          >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.15rem', paddingBottom: '0.75rem', borderBottom: '1px solid #F1F5F9' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                      <circle cx="12" cy="12" r="9.5" stroke="#0F172A" strokeWidth="2" fill="none" />
                      <circle cx="12" cy="7.2" r="1.3" fill="#0F172A" />
                      <path d="M10.8 11H12V16.5H13.2" stroke="#0F172A" strokeWidth="2" strokeLinecap="square" />
                    </svg>
                    <h3 style={{ fontSize: '1.15rem', fontWeight: 900, color: '#0F172A', margin: 0 }}>
                      Purchase Order Status Definitions
                    </h3>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowLegendModal(false)}
                    style={{ background: 'none', border: 'none', fontSize: '1.3rem', cursor: 'pointer', fontWeight: 800, color: '#64748B', lineHeight: 1 }}
                  >
                    &times;
                  </button>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', background: '#F8FAFC', padding: '0.75rem 0.95rem', borderRadius: '10px', border: '1px solid #E2E8F0' }}>
                    <span style={{ background: '#FEF3C7', color: '#B45309', fontWeight: 800, padding: '0.25rem 0.65rem', borderRadius: '9999px', fontSize: '0.75rem', whiteSpace: 'nowrap', width: '125px', textAlign: 'center' }}>
                      Counter Proposed
                    </span>
                    <span style={{ fontSize: '0.82rem', color: '#475569', fontWeight: 600, lineHeight: 1.4 }}>
                      Supplier requested price, quantity, or delivery lead time revisions.
                    </span>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', background: '#F8FAFC', padding: '0.75rem 0.95rem', borderRadius: '10px', border: '1px solid #E2E8F0' }}>
                    <span style={{ background: '#DCFCE7', color: '#166534', fontWeight: 800, padding: '0.25rem 0.65rem', borderRadius: '9999px', fontSize: '0.75rem', whiteSpace: 'nowrap', width: '125px', textAlign: 'center' }}>
                      Accepted
                    </span>
                    <span style={{ fontSize: '0.82rem', color: '#475569', fontWeight: 600, lineHeight: 1.4 }}>
                      Order confirmed by both parties and component shipment is active.
                    </span>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', background: '#F8FAFC', padding: '0.75rem 0.95rem', borderRadius: '10px', border: '1px solid #E2E8F0' }}>
                    <span style={{ background: '#F1F5F9', color: '#475569', fontWeight: 800, padding: '0.25rem 0.65rem', borderRadius: '9999px', fontSize: '0.75rem', whiteSpace: 'nowrap', width: '125px', textAlign: 'center' }}>
                      Delivered
                    </span>
                    <span style={{ fontSize: '0.82rem', color: '#475569', fontWeight: 600, lineHeight: 1.4 }}>
                      Raw materials received at warehouse and reserved for assembly.
                    </span>
                  </div>
                </div>
              </div>
            </div>
          )}

      {/* Supplier Counter Proposals Admin Review Card */}
      {(mode === 'counter_only' || mode === 'all') && (
        <AdminCounterReview
          purchaseOrders={pos}
          onProposalAction={handleProposalAction}
        />
      )}

      {/* Purchase Orders Registry Table */}
      {(mode === 'registry_only' || mode === 'all') && (
        <div className="rent-card" style={{ padding: 0, overflow: 'hidden' }}>
          {/* Reference Design Integrated Gray Filter Bar */}
          <div className="filter-bar-gray" style={{ margin: '1.25rem 1.25rem 1rem 1.25rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flex: 1 }}>
              <span className="material-symbols-outlined" style={{ fontSize: '18px', color: '#9CA3AF' }}>search</span>
              <input
                type="text"
                className="filter-input-gray"
                placeholder="Filter by Keywords..."
                value={searchQuery}
                onChange={(e) => { setSearchQuery(e.target.value); setCurrentPage(1); }}
              />
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                <span style={{ fontSize: '0.82rem', color: '#6B7280' }}>Status:</span>
                <select
                  className="filter-select-gray"
                  value={statusFilter}
                  onChange={(e) => { setStatusFilter(e.target.value); setCurrentPage(1); }}
                >
                  <option value="All">All ({pos.length})</option>
                  <option value="Accepted">Accepted ({pos.filter(p => p.status === 'Accepted').length})</option>
                  <option value="Pending">Pending ({pos.filter(p => p.status === 'Pending' || p.status === 'Sent' || p.status === 'Counter Proposed').length})</option>
                  <option value="Rejected">Rejected ({pos.filter(p => p.status === 'Rejected').length})</option>
                  <option value="Delivered">Delivered ({pos.filter(p => p.status === 'Delivered' || p.status === 'Completed').length})</option>
                </select>
              </div>

              {(searchQuery || statusFilter !== 'All') && (
                <button
                  type="button"
                  onClick={() => { setSearchQuery(''); setStatusFilter('All'); setCurrentPage(1); }}
                  title="Clear Filters"
                  style={{ background: 'transparent', border: 'none', color: '#9CA3AF', cursor: 'pointer', fontSize: '1.1rem', padding: 0 }}
                >
                  ×
                </button>
              )}
            </div>
          </div>

          <div className="table-wrapper" style={{ margin: 0, borderTop: '1px solid #E5E7EB', borderBottom: '1px solid #E5E7EB', borderLeft: 'none', borderRight: 'none', borderRadius: 0, overflowX: 'auto' }}>
            <table className="grid-table" style={{ width: '100%', minWidth: '850px' }}>
              <thead>
                <tr>
                  <th style={{ position: 'sticky', left: 0, zIndex: 3, background: '#F9FAFB', paddingLeft: '1.25rem', minWidth: '100px' }}>ID</th>
                  <th style={{ position: 'sticky', left: '100px', zIndex: 3, background: '#F9FAFB', minWidth: '120px' }}>Sales Order ID</th>
                  <th style={{ position: 'sticky', left: '220px', zIndex: 3, background: '#F9FAFB', minWidth: '160px', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>Supplier Name</th>
                  <th style={{ minWidth: '110px' }}>Quantity</th>
                  <th style={{ minWidth: '110px' }}>Unit Price</th>
                  <th style={{ minWidth: '120px' }}>Total Cost</th>
                  <th style={{ minWidth: '120px' }}>Order Date</th>
                  <th style={{ position: 'sticky', right: 0, zIndex: 3, background: '#F9FAFB', paddingRight: '1.25rem', minWidth: '130px', boxShadow: '-3px 0 6px -2px rgba(0,0,0,0.08)' }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan="8" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)', fontSize: '13px' }}>
                      Loading purchase orders dataset...
                    </td>
                  </tr>
                ) : paginatedPOs.length === 0 ? (
                  <tr>
                    <td colSpan="8" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)', fontSize: '13px' }}>
                      No purchase orders found matching '{searchQuery}' ({statusFilter}).
                    </td>
                  </tr>
                ) : (
                  paginatedPOs.map((p) => {
                    let badgeClass = 'tag-sky';
                    if (p.status === 'Accepted' || p.status === 'Delivered' || p.status === 'Completed') {
                      badgeClass = 'tag-success';
                    } else if (p.status === 'Counter Proposed' || p.status === 'Pending' || p.status === 'Sent') {
                      badgeClass = 'tag-warning';
                    } else if (p.status === 'Rejected') {
                      badgeClass = 'tag-danger';
                    }

                    const poItems = itemsByPoId[p.purchase_order_id];
                    const primaryItem = poItems?.[0];
                    const qty = (primaryItem && primaryItem.quantity) ? parseFloat(primaryItem.quantity) : (parseFloat(p.quantity) || 1000);
                    const price = (primaryItem && primaryItem.unit_price) ? parseFloat(primaryItem.unit_price) : (parseFloat(p.unit_price) || 12.50);
                    const total = (primaryItem && primaryItem.total_price) ? parseFloat(primaryItem.total_price) : (qty * price);

                    return (
                      <tr key={p.purchase_order_id} style={{ background: '#FFFFFF' }}>
                        <td style={{ position: 'sticky', left: 0, zIndex: 2, background: '#FFFFFF', paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                          {p.purchase_order_id}
                        </td>
                        <td style={{ position: 'sticky', left: '100px', zIndex: 2, background: '#FFFFFF', fontSize: '13px', fontWeight: 600 }}>
                          <code className="tag-code" style={{ background: '#F3E8FF', color: '#7E22CE', border: '1px solid #E9D5FF' }}>
                            {p.sales_order_id || 'SO0201'}
                          </code>
                        </td>
                        <td style={{ position: 'sticky', left: '220px', zIndex: 2, background: '#FFFFFF', fontSize: '13px', fontWeight: 600, color: '#374151', overflow: 'hidden', textOverflow: 'ellipsis', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                          {p.supplier_name || 'IndoSteel Works'}
                        </td>
                        <td style={{ fontSize: '13px', fontWeight: 600, color: '#374151' }}>{qty.toLocaleString()}</td>
                        <td style={{ fontSize: '13px', fontWeight: 600, color: '#475569' }}>${price.toFixed(2)}</td>
                        <td style={{ fontSize: '13px', fontWeight: 600, color: '#374151' }}>${total.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
                        <td style={{ fontSize: '13px', fontWeight: 600, color: '#475569' }}>{p.order_date || '2026-08-01'}</td>
                        <td style={{ position: 'sticky', right: 0, zIndex: 2, background: '#FFFFFF', paddingRight: '1.25rem', boxShadow: '-3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                          <span className={`tag-badge ${badgeClass}`} style={{ fontSize: '0.74rem', fontWeight: 600 }}>
                            {p.status}
                          </span>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

        {/* Modern Enterprise Table Pagination Bar */}
        {filteredPOs.length > 0 && (
          <div style={{
            display: 'flex',
            justify: 'space-between',
            alignItems: 'center',
            padding: '1rem 1.25rem 1.25rem 1.25rem',
            margin: 0,
            flexWrap: 'wrap',
            gap: '1rem',
            fontSize: '0.85rem',
            color: '#6B7280'
          }}>
            <div>
              Showing <strong>{startIndex + 1}–{Math.min(startIndex + pageSize, filteredPOs.length)}</strong> of <strong>{filteredPOs.length}</strong> row(s) selected.
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#374151', fontWeight: 600 }}>
                <span>Rows per page</span>
                <select
                  value={pageSize}
                  onChange={(e) => {
                    setPageSize(Number(e.target.value));
                    setCurrentPage(1);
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
                Page {currentPage} of {totalPages}
              </div>

              <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                <button
                  type="button"
                  disabled={currentPage === 1}
                  onClick={() => setCurrentPage(1)}
                  title="First Page"
                  style={{
                    width: '32px',
                    height: '32px',
                    borderRadius: '8px',
                    border: '1px solid #E5E7EB',
                    background: currentPage === 1 ? '#F9FAFB' : '#FFFFFF',
                    color: currentPage === 1 ? '#D1D5DB' : '#374151',
                    cursor: currentPage === 1 ? 'not-allowed' : 'pointer',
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
                  disabled={currentPage === 1}
                  onClick={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
                  title="Previous Page"
                  style={{
                    width: '32px',
                    height: '32px',
                    borderRadius: '8px',
                    border: '1px solid #E5E7EB',
                    background: currentPage === 1 ? '#F9FAFB' : '#FFFFFF',
                    color: currentPage === 1 ? '#D1D5DB' : '#374151',
                    cursor: currentPage === 1 ? 'not-allowed' : 'pointer',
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
                  disabled={currentPage === totalPages}
                  onClick={() => setCurrentPage((prev) => Math.min(totalPages, prev + 1))}
                  title="Next Page"
                  style={{
                    width: '32px',
                    height: '32px',
                    borderRadius: '8px',
                    border: '1px solid #E5E7EB',
                    background: currentPage === totalPages ? '#F9FAFB' : '#FFFFFF',
                    color: currentPage === totalPages ? '#D1D5DB' : '#374151',
                    cursor: currentPage === totalPages ? 'not-allowed' : 'pointer',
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
                  disabled={currentPage === totalPages}
                  onClick={() => setCurrentPage(totalPages)}
                  title="Last Page"
                  style={{
                    width: '32px',
                    height: '32px',
                    borderRadius: '8px',
                    border: '1px solid #E5E7EB',
                    background: currentPage === totalPages ? '#F9FAFB' : '#FFFFFF',
                    color: currentPage === totalPages ? '#D1D5DB' : '#374151',
                    cursor: currentPage === totalPages ? 'not-allowed' : 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: 700,
                    fontSize: '0.8rem'
                  }}
                >
                  »
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
      )}

      {/* New PO Creation Modal */}
      {isPOModalOpen && (
        <PurchaseOrderModal
          isOpen={isPOModalOpen}
          onClose={() => setIsPOModalOpen(false)}
          onSuccess={fetchProcurementData}
          onPOCreated={fetchProcurementData}
          suppliers={suppliers}
          activeSOId={activeSOId}
        />
      )}

    </div>
  );
};

export default ProcurementPage;
