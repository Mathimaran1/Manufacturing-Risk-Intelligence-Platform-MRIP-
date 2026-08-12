import React, { useEffect, useState, useRef } from 'react';
import { getPurchaseOrderItems } from '../services/mripService';

const AdminCounterReview = ({ purchaseOrders = [], onProposalAction }) => {
  const poList = Array.isArray(purchaseOrders) ? purchaseOrders : [];
  const counterProposedPOs = poList.filter(p => p && (p.status === 'Counter Proposed' || p.status === 'Counter Proposal'));

  const [loadingMap, setLoadingMap] = useState({});
  const [deleteConfirmModalPo, setDeleteConfirmModalPo] = useState(null);
  const [selectedProposalPoId, setSelectedProposalPoId] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [itemsByPoId, setItemsByPoId] = useState({});
  const [counterFormPo, setCounterFormPo] = useState(null);
  const [counterForm, setCounterForm] = useState({ quantity: '', price: '', deliveryDate: '', notes: '' });

  // A proposal admin already responded to (tagged on submit) is awaiting the
  // supplier's next move — nothing left for admin to do until they respond.
  const isAwaitingSupplier = (po) => (po?.counter_proposal_notes || '').startsWith('[Admin Counter]');
  const displayNote = (po) => (po?.counter_proposal_notes || '').replace(/^\[Admin Counter\]\s*/, '');

  const openCounterForm = (po) => {
    setCounterFormPo(po);
    setCounterForm({
      quantity: po.proposed_quantity ?? '',
      price: po.proposed_unit_price ?? '',
      deliveryDate: po.proposed_delivery_date ?? '',
      notes: ''
    });
  };

  const detailTableRef = useRef(null);

  const pageSize = 5;
  const totalPages = Math.ceil(counterProposedPOs.length / pageSize);
  const paginatedPOs = counterProposedPOs.slice((currentPage - 1) * pageSize, currentPage * pageSize);
  const paginatedPoIdsKey = paginatedPOs.map(p => p.purchase_order_id).join(',');

  // Fetch real line-item quantity/price for POs on screen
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
  }, [paginatedPoIdsKey]);

  // Handle selecting a proposal and smooth scrolling to detail card below
  const handleSelectProposal = (po) => {
    setSelectedProposalPoId(po.purchase_order_id);
    setTimeout(() => {
      if (detailTableRef.current) {
        detailTableRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }, 50);
  };

  const handleAction = async (po, action, customData = null) => {
    const poId = po.purchase_order_id;
    setLoadingMap(prev => ({ ...prev, [poId]: action }));
    try {
      if (onProposalAction) {
        await onProposalAction(poId, action, customData);
      }
    } catch (err) {
      console.error(`Error processing ${action} for PO ${poId}:`, err);
    } finally {
      setLoadingMap(prev => ({ ...prev, [poId]: null }));
    }
  };

  const handleSubmitCounter = async () => {
    if (!counterFormPo) return;
    const po = counterFormPo;
    setCounterFormPo(null);
    await handleAction(po, 'counter', {
      proposedQuantity: counterForm.quantity !== '' ? counterForm.quantity : null,
      proposedUnitPrice: counterForm.price !== '' ? counterForm.price : null,
      proposedDeliveryDate: counterForm.deliveryDate || null,
      notes: counterForm.notes
    });
  };

  if (counterProposedPOs.length === 0) {
    return (
      <div className="rent-card" style={{ padding: '1.25rem', marginBottom: '1.5rem', background: '#FFFFFF', border: '1px solid #E2E8F0', borderRadius: '14px' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <h4 style={{ fontSize: '1rem', fontWeight: 900, color: '#0F172A', marginBottom: '0.15rem' }}>
              Supplier Counter Proposals (0 Pending)
            </h4>
            <p style={{ fontSize: '0.82rem', color: '#64748B' }}>
              No supplier counter proposals currently awaiting Admin review.
            </p>
          </div>
          <span style={{ background: '#DCFCE7', color: '#16A34A', fontWeight: 800, padding: '0.35rem 0.85rem', borderRadius: '9999px', fontSize: '0.78rem' }}>
            All Proposal Reviews Up to Date
          </span>
        </div>
      </div>
    );
  }

  // Always derived fresh from the live list — never a frozen snapshot, so
  // once a proposal is accepted/rejected and drops out of counterProposedPOs
  // this automatically falls through to the next one instead of continuing
  // to show stale data for a proposal that no longer needs review.
  const currentDetailPo = counterProposedPOs.find(p => p.purchase_order_id === selectedProposalPoId) || counterProposedPOs[0];

  return (
    <div>
      {/* 1. Main Directory Table (Stays at Top) */}
      <div className="rent-card" style={{ padding: 0, overflow: 'hidden', marginBottom: '1.5rem', border: '1px solid #E2E8F0', background: '#FFFFFF', borderRadius: '14px' }}>
        <div className="table-wrapper" style={{ margin: 0, borderTop: 'none', borderBottom: '1px solid #E5E7EB', borderLeft: 'none', borderRight: 'none', borderRadius: 0, overflowX: 'auto' }}>
          <table className="grid-table" style={{ width: '100%', minWidth: '850px' }}>
            <thead>
              <tr>
                <th style={{ position: 'sticky', left: 0, zIndex: 3, background: '#F9FAFB', paddingLeft: '1.25rem', minWidth: '110px' }}>PO ID</th>
                <th style={{ position: 'sticky', left: '110px', zIndex: 3, background: '#F9FAFB', minWidth: '180px', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>SUPPLIER</th>
                <th style={{ minWidth: '140px' }}>SALES ORDER</th>
                <th style={{ position: 'sticky', right: 0, zIndex: 3, background: '#F9FAFB', paddingRight: '1.25rem', textAlign: 'right', minWidth: '180px', boxShadow: '-3px 0 6px -2px rgba(0,0,0,0.08)' }}>ACTIONS</th>
              </tr>
            </thead>
            <tbody>
              {paginatedPOs.map((po) => {
                const poId = po.purchase_order_id;
                const isSelected = currentDetailPo?.purchase_order_id === poId;
                const isApproving = loadingMap[poId] === 'approve';
                const isRejecting = loadingMap[poId] === 'reject';
                const isProcessing = isApproving || isRejecting;

                return (
                  <tr key={poId} style={{ background: isSelected ? '#F0F9FF' : '#FFFFFF' }}>
                    {/* PO ID */}
                    <td style={{ position: 'sticky', left: 0, zIndex: 2, background: isSelected ? '#F0F9FF' : '#FFFFFF', paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                      <code className="tag-code" style={{ background: '#F1F5F9', border: '1px solid #E2E8F0', color: '#334155' }}>
                        {poId}
                      </code>
                    </td>

                    {/* Supplier Name */}
                    <td style={{ position: 'sticky', left: '110px', zIndex: 2, background: isSelected ? '#F0F9FF' : '#FFFFFF', fontSize: '13px', fontWeight: 600, color: '#0F172A', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                      {po.supplier_name || 'IndoSteel Works'}
                    </td>

                    {/* Sales Order ID */}
                    <td style={{ fontSize: '13px', fontWeight: 600 }}>
                      <code className="tag-code" style={{ background: '#F3E8FF', color: '#7E22CE', border: '1px solid #E9D5FF' }}>
                        {po.sales_order_id || 'SO0204'}
                      </code>
                    </td>

                    {/* Actions Text Button */}
                    <td style={{ position: 'sticky', right: 0, zIndex: 2, background: isSelected ? '#F0F9FF' : '#FFFFFF', paddingRight: '1.25rem', textAlign: 'right', boxShadow: '-3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                      <button
                        type="button"
                        disabled={isProcessing}
                        onClick={() => handleSelectProposal(po)}
                        style={{
                          background: 'none',
                          border: 'none',
                          color: '#2563EB',
                          fontSize: '13px',
                          fontWeight: 600,
                          cursor: 'pointer',
                          padding: 0,
                          textDecoration: 'underline'
                        }}
                      >
                        View Counter Proposal →
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar */}
        {counterProposedPOs.length > 0 && (
          <div style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            padding: '1rem 1.25rem',
            margin: 0,
            flexWrap: 'wrap',
            gap: '1rem',
            fontSize: '0.85rem',
            color: '#6B7280'
          }}>
            <div style={{ fontSize: '13px', color: '#64748B', fontWeight: 500 }}>
              Showing <strong style={{ color: '#111827', fontWeight: 600 }}>{(currentPage - 1) * pageSize + 1}–{Math.min(currentPage * pageSize, counterProposedPOs.length)}</strong> of <strong style={{ color: '#111827', fontWeight: 600 }}>{counterProposedPOs.length}</strong> proposal(s) selected.
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
              <div style={{ color: '#111827', fontWeight: 600, fontSize: '13px' }}>
                Page <strong style={{ color: '#111827' }}>{currentPage}</strong> of <strong style={{ color: '#111827' }}>{totalPages}</strong>
              </div>

              <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                <button type="button" disabled={currentPage === 1} onClick={() => setCurrentPage(1)} style={{ width: '32px', height: '32px', borderRadius: '8px', border: '1px solid #E5E7EB', background: currentPage === 1 ? '#F9FAFB' : '#FFFFFF', color: currentPage === 1 ? '#D1D5DB' : '#374151', cursor: currentPage === 1 ? 'not-allowed' : 'pointer', fontWeight: 700 }}>«</button>
                <button type="button" disabled={currentPage === 1} onClick={() => setCurrentPage(p => Math.max(p - 1, 1))} style={{ width: '32px', height: '32px', borderRadius: '8px', border: '1px solid #E5E7EB', background: currentPage === 1 ? '#F9FAFB' : '#FFFFFF', color: currentPage === 1 ? '#D1D5DB' : '#374151', cursor: currentPage === 1 ? 'not-allowed' : 'pointer', fontWeight: 700 }}>‹</button>
                <button type="button" disabled={currentPage === totalPages} onClick={() => setCurrentPage(p => Math.min(p + 1, totalPages))} style={{ width: '32px', height: '32px', borderRadius: '8px', border: '1px solid #E5E7EB', background: currentPage === totalPages ? '#F9FAFB' : '#FFFFFF', color: currentPage === totalPages ? '#D1D5DB' : '#374151', cursor: currentPage === totalPages ? 'not-allowed' : 'pointer', fontWeight: 700 }}>›</button>
                <button type="button" disabled={currentPage === totalPages} onClick={() => setCurrentPage(totalPages)} style={{ width: '32px', height: '32px', borderRadius: '8px', border: '1px solid #E5E7EB', background: currentPage === totalPages ? '#F9FAFB' : '#FFFFFF', color: currentPage === totalPages ? '#D1D5DB' : '#374151', cursor: currentPage === totalPages ? 'not-allowed' : 'pointer', fontWeight: 700 }}>»</button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* 2. Detailed Counter Proposal Card (Clean "Counter Proposal (#ID)" title with Symbol-Only Buttons) */}
      {currentDetailPo && (() => {
        const po = currentDetailPo;
        const poItems = itemsByPoId[po.purchase_order_id] || [];
        const primaryItem = poItems[0];

        const origQty = primaryItem ? parseFloat(primaryItem.quantity) : (parseFloat(po.quantity) || 1000);
        const origPrice = primaryItem ? parseFloat(primaryItem.unit_price) : (parseFloat(po.unit_price) || 12.50);
        const origTotal = origQty * origPrice;

        const proposedQty = po.proposed_quantity != null ? parseFloat(po.proposed_quantity) : origQty;
        const proposedPrice = po.proposed_unit_price != null ? parseFloat(po.proposed_unit_price) : origPrice;
        const proposedTotal = proposedQty * proposedPrice;

        const qtyDiff = proposedQty - origQty;
        const priceDiff = proposedPrice - origPrice;
        const totalDiff = proposedTotal - origTotal;

        const isApproving = loadingMap[po.purchase_order_id] === 'approve';
        const isRejecting = loadingMap[po.purchase_order_id] === 'reject';
        const isProcessing = isApproving || isRejecting;

        return (
          <div ref={detailTableRef} style={{ scrollMarginTop: '1.5rem' }}>
            <div className="rent-card" style={{ marginBottom: '2rem', padding: '1.4rem 1.6rem' }}>
              {/* Header: Title "Counter Proposal (#PO...)" & Symbol-Only Buttons */}
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem', flexWrap: 'wrap', gap: '1rem' }}>
                <div>
                  <h3 style={{ fontSize: '1.25rem', fontWeight: 800, color: '#0F172A', margin: 0 }}>
                    Counter Proposal (#{po.purchase_order_id})
                  </h3>
                </div>

                {/* Symbol-Only Action Buttons (✓, counter, and ✕) — or a waiting badge if admin already countered */}
                {isAwaitingSupplier(po) ? (
                  <span className="tag-badge" style={{ background: '#E0F2FE', color: '#0369A1', fontSize: '0.78rem', fontWeight: 700, padding: '0.4rem 0.85rem' }}>
                    Awaiting Supplier Response
                  </span>
                ) : (
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <button
                    type="button"
                    disabled={isProcessing}
                    onClick={() => handleAction(po, 'approve')}
                    title="Accept Proposal"
                    style={{
                      background: '#DCFCE7',
                      color: '#15803D',
                      border: '1px solid #86EFAC',
                      width: '36px',
                      height: '36px',
                      borderRadius: '8px',
                      cursor: isProcessing ? 'not-allowed' : 'pointer',
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      transition: 'all 0.15s ease'
                    }}
                  >
                    <span className="material-symbols-outlined" style={{ fontSize: '20px', fontWeight: 'bold' }}>check</span>
                  </button>

                  <button
                    type="button"
                    disabled={isProcessing}
                    onClick={() => openCounterForm(po)}
                    title="Counter with Revised Terms"
                    style={{
                      background: '#E0F2FE',
                      color: '#0369A1',
                      border: '1px solid #7DD3FC',
                      width: '36px',
                      height: '36px',
                      borderRadius: '8px',
                      cursor: isProcessing ? 'not-allowed' : 'pointer',
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      transition: 'all 0.15s ease'
                    }}
                  >
                    <span className="material-symbols-outlined" style={{ fontSize: '20px', fontWeight: 'bold' }}>sync_alt</span>
                  </button>

                  <button
                    type="button"
                    disabled={isProcessing}
                    onClick={() => setDeleteConfirmModalPo(po)}
                    title="Reject Proposal"
                    style={{
                      background: '#FEE2E2',
                      color: '#DC2626',
                      border: '1px solid #FCA5A5',
                      width: '36px',
                      height: '36px',
                      borderRadius: '8px',
                      cursor: isProcessing ? 'not-allowed' : 'pointer',
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      transition: 'all 0.15s ease'
                    }}
                  >
                    <span className="material-symbols-outlined" style={{ fontSize: '20px', fontWeight: 'bold' }}>close</span>
                  </button>
                </div>
                )}
              </div>

              {/* 4 Clean Summary Bento Metric Cards */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
                <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '12px', padding: '0.9rem 1.1rem' }}>
                  <div style={{ fontSize: '0.72rem', color: '#0F172A', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                    ORIGINAL PO COST
                  </div>
                  <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#0F172A', marginTop: '0.3rem' }}>
                    ${origTotal >= 1000 ? `${(origTotal / 1000).toFixed(1)}k` : origTotal.toFixed(2)}
                  </div>
                </div>

                <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '12px', padding: '0.9rem 1.1rem' }}>
                  <div style={{ fontSize: '0.72rem', color: '#0F172A', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                    PROPOSED REVISED COST
                  </div>
                  <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#0F172A', marginTop: '0.3rem' }}>
                    ${proposedTotal >= 1000 ? `${(proposedTotal / 1000).toFixed(1)}k` : proposedTotal.toFixed(2)}
                  </div>
                </div>

                <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '12px', padding: '0.9rem 1.1rem' }}>
                  <div style={{ fontSize: '0.72rem', color: '#0F172A', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                    COST VARIANCE
                  </div>
                  <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#0F172A', marginTop: '0.3rem' }}>
                    {totalDiff === 0 ? '$0.00' : `${totalDiff > 0 ? '+' : '-'}$${Math.abs(totalDiff >= 1000 ? totalDiff / 1000 : totalDiff).toFixed(1)}${Math.abs(totalDiff) >= 1000 ? 'k' : ''}`}
                  </div>
                </div>

                <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '12px', padding: '0.9rem 1.1rem' }}>
                  <div style={{ fontSize: '0.72rem', color: '#0F172A', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                    DELIVERY LEAD TIME
                  </div>
                  <div style={{ fontSize: '1.15rem', fontWeight: 800, color: '#0F172A', marginTop: '0.35rem' }}>
                    {po.proposed_delivery_date || 'On Schedule'}
                  </div>
                </div>
              </div>

              {/* Detailed Breakdown Table */}
              <div className="table-wrapper" style={{ margin: 0, border: '1px solid #E2E8F0', borderRadius: '12px', overflowX: 'auto' }}>
                <table className="grid-table" style={{ width: '100%', minWidth: '850px' }}>
                  <thead>
                    <tr>
                      <th style={{ paddingLeft: '1.25rem', fontWeight: 700 }}>ITEM / COMPONENT</th>
                      <th style={{ fontWeight: 700 }}>ORIGINAL ORDER TERMS</th>
                      <th style={{ fontWeight: 700 }}>SUPPLIER COUNTER-PROPOSAL</th>
                      <th style={{ fontWeight: 700 }}>VARIANCE</th>
                      <th style={{ paddingRight: '1.25rem', fontWeight: 700 }}>SUPPLIER NOTE</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr style={{ background: '#FFFFFF' }}>
                      {/* Item Name */}
                      <td style={{ paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 700, color: '#0F172A' }}>
                        {primaryItem ? (primaryItem.item_name || primaryItem.material_name || 'Component Order') : (po.product_name || 'Voltage Stabilizer Batch')}
                      </td>

                      {/* Original Terms */}
                      <td style={{ fontSize: '13px', fontWeight: 600, color: '#0F172A' }}>
                        <div>{origQty.toLocaleString()} units</div>
                        <div style={{ fontWeight: 500, fontSize: '0.78rem' }}>@ ${origPrice.toFixed(2)}/unit</div>
                      </td>

                      {/* Counter Proposal Terms */}
                      <td style={{ fontSize: '13px', fontWeight: 700, color: '#0F172A' }}>
                        <div>{proposedQty.toLocaleString()} units</div>
                        <div style={{ fontWeight: 600, fontSize: '0.78rem' }}>@ ${proposedPrice.toFixed(2)}/unit</div>
                        {po.proposed_delivery_date && (
                          <div style={{ fontSize: '0.75rem', fontWeight: 600 }}>Delivery: {po.proposed_delivery_date}</div>
                        )}
                      </td>

                      {/* Variance */}
                      <td style={{ fontSize: '13px', fontWeight: 700, color: '#0F172A' }}>
                        <div>{qtyDiff === 0 ? 'Qty: Same' : `Qty: ${qtyDiff > 0 ? '+' : ''}${qtyDiff.toLocaleString()}`}</div>
                        <div style={{ fontSize: '0.78rem' }}>{priceDiff === 0 ? 'Price: Same' : `Price: ${priceDiff > 0 ? '+' : ''}$${priceDiff.toFixed(2)}`}</div>
                      </td>

                      {/* Supplier Note — wraps within its column instead of overflowing past it */}
                      <td style={{ paddingRight: '1.25rem', fontSize: '12.5px', color: '#0F172A', fontStyle: 'italic', maxWidth: '280px', whiteSpace: 'normal', wordBreak: 'break-word', verticalAlign: 'top', lineHeight: 1.5 }}>
                        "{displayNote(po) || 'Requesting revised terms following raw material cost adjustments.'}"
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        );
      })()}

      {/* Reject PO Confirmation Modal */}
      {deleteConfirmModalPo && (
        <div className="modal-overlay" style={{ zIndex: 1400 }} onClick={() => setDeleteConfirmModalPo(null)}>
          <div className="modal-card" style={{ maxWidth: '480px', padding: '1.75rem' }} onClick={(e) => e.stopPropagation()}>
            <h3 style={{ fontSize: '1.25rem', fontWeight: 900, color: '#0F172A', marginBottom: '0.6rem' }}>
              Confirm Counter-Proposal Rejection
            </h3>
            <p style={{ color: '#475569', fontSize: '0.92rem', lineHeight: 1.5, marginBottom: '1.5rem' }}>
              Are you sure you want to reject <strong>PO #{deleteConfirmModalPo.purchase_order_id}</strong> ({deleteConfirmModalPo.supplier_name})'s counter-proposal? The PO will be marked Rejected and alternative suppliers will be recommended.
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.65rem' }}>
              <button
                type="button"
                className="btn-sky"
                onClick={() => setDeleteConfirmModalPo(null)}
                style={{ padding: '0.5rem 1.25rem', fontSize: '0.86rem', fontWeight: 800 }}
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => {
                  const poToReject = deleteConfirmModalPo;
                  setDeleteConfirmModalPo(null);
                  handleAction(poToReject, 'reject');
                }}
                style={{ background: '#DC2626', color: 'white', border: 'none', padding: '0.5rem 1.25rem', fontSize: '0.86rem', fontWeight: 800, borderRadius: '8px', cursor: 'pointer' }}
              >
                Confirm Rejection
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Admin Counter-Proposal Form Modal */}
      {counterFormPo && (
        <div className="modal-overlay" style={{ zIndex: 1400 }} onClick={() => setCounterFormPo(null)}>
          <div className="modal-card" style={{ maxWidth: '480px', padding: '1.75rem' }} onClick={(e) => e.stopPropagation()}>
            <h3 style={{ fontSize: '1.25rem', fontWeight: 900, color: '#0F172A', marginBottom: '0.3rem' }}>
              Counter PO #{counterFormPo.purchase_order_id}
            </h3>
            <p style={{ color: '#64748B', fontSize: '0.85rem', marginBottom: '1.25rem' }}>
              Send revised terms back to <strong>{counterFormPo.supplier_name}</strong>. The PO stays in Counter Proposal status, awaiting their response.
            </p>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem', marginBottom: '0.85rem' }}>
              <div className="form-group" style={{ margin: 0 }}>
                <label className="form-label">Quantity</label>
                <input
                  type="number"
                  className="form-input"
                  value={counterForm.quantity}
                  min="1"
                  onChange={(e) => setCounterForm(prev => ({ ...prev, quantity: e.target.value }))}
                />
              </div>
              <div className="form-group" style={{ margin: 0 }}>
                <label className="form-label">Unit Price ($)</label>
                <input
                  type="number"
                  className="form-input"
                  value={counterForm.price}
                  step="0.01"
                  min="0"
                  onChange={(e) => setCounterForm(prev => ({ ...prev, price: e.target.value }))}
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Delivery Date</label>
              <input
                type="date"
                className="form-input"
                value={counterForm.deliveryDate}
                onChange={(e) => setCounterForm(prev => ({ ...prev, deliveryDate: e.target.value }))}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Note to Supplier</label>
              <textarea
                className="form-input"
                rows={3}
                value={counterForm.notes}
                placeholder="e.g. We can accept the delivery extension but only at the original price."
                onChange={(e) => setCounterForm(prev => ({ ...prev, notes: e.target.value }))}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.65rem', marginTop: '1.25rem' }}>
              <button
                type="button"
                className="btn-sky"
                onClick={() => setCounterFormPo(null)}
                style={{ padding: '0.5rem 1.25rem', fontSize: '0.86rem', fontWeight: 800 }}
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSubmitCounter}
                style={{ background: '#0284C7', color: 'white', border: 'none', padding: '0.5rem 1.25rem', fontSize: '0.86rem', fontWeight: 800, borderRadius: '8px', cursor: 'pointer' }}
              >
                Send Counter to Supplier
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default AdminCounterReview;
