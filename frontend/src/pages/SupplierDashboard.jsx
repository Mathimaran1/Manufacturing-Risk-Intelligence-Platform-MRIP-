import React, { useState, useEffect, useMemo } from 'react';
import { getAuditLogs } from '../services/auditLogService';
import { getPurchaseOrders, getPurchaseOrderItems, supplierAcceptPO, supplierRejectPO, supplierCounterProposal } from '../services/mripService';

// Clean Info Circle Icon SVG (matches exact user-selected style)
const InfoCircleIcon = ({ size = 20, color = '#0F172A', onClick, title }) => (
  <svg
    onClick={onClick}
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke={color}
    strokeWidth="2.2"
    strokeLinecap="round"
    strokeLinejoin="round"
    style={{ cursor: onClick ? 'pointer' : 'default', verticalAlign: 'middle', display: 'inline-block' }}
    title={title}
  >
    <circle cx="12" cy="12" r="10" />
    <line x1="12" y1="16" x2="12" y2="12" />
    <line x1="12" y1="8" x2="12.01" y2="8" strokeWidth="3" />
  </svg>
);

const SupplierDashboard = ({ user, activeSubTab = 'overview', setActiveSubTab }) => {
  const activeTab = activeSubTab || 'overview';

  // Identity is resolved once at login (LoginModal) against the real supplier directory —
  // no re-lookup or fabricated fallback here.
  const activeVendorId = user?.supplier_id || null;
  const activeVendorName = user?.supplier_name || user?.username || 'Supplier';
  const supplierTrustScore = user?.trust_score ?? null;

  const [allSystemPOs, setAllSystemPOs] = useState([]);
  const [itemsByPoId, setItemsByPoId] = useState({});
  const [purchaseOrders, setPurchaseOrders] = useState([]);
  const [auditLogsList, setAuditLogsList] = useState([]);
  const [loading, setLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState('newest');
  const [showInfoGuide, setShowInfoGuide] = useState(false);
  const [activeCounterPoId, setActiveCounterPoId] = useState(null);
  const [actionSuccessMsg, setActionSuccessMsg] = useState('');

  const [currentPage, setCurrentPage] = useState(1);
  const [perfCurrentPage, setPerfCurrentPage] = useState(1);
  const [perfSearchQuery, setPerfSearchQuery] = useState('');
  const [perfStatusFilter, setPerfStatusFilter] = useState('All');
  const [perfSortBy, setPerfSortBy] = useState('newest');

  const [historyCurrentPage, setHistoryCurrentPage] = useState(1);
  const [historySearchQuery, setHistorySearchQuery] = useState('');
  const [historyStatusFilter, setHistoryStatusFilter] = useState('All');
  const [historySortBy, setHistorySortBy] = useState('newest');

  const [pageSize, setPageSize] = useState(10);

  // Form state for supplier counter proposals
  const [counterFormMap, setCounterFormMap] = useState({});

  const fetchSystemPOs = () => {
    getPurchaseOrders().then(allPOs => {
      if (Array.isArray(allPOs)) setAllSystemPOs(allPOs);
    }).catch(() => {});
  };

  useEffect(() => {
    fetchSystemPOs();
    getAuditLogs().then(rows => setAuditLogsList(rows || [])).catch(() => {});
  }, []);

  // Top navbar info icon (Navbar.jsx) dispatches this for activeTab === 'supplier_orders'
  useEffect(() => {
    const handleOpenInfo = () => setShowInfoGuide(true);
    window.addEventListener('mrip-open-supplier-po-info', handleOpenInfo);
    return () => window.removeEventListener('mrip-open-supplier-po-info', handleOpenInfo);
  }, []);

  // Real POs assigned to this supplier — matched by supplier_id, not fuzzy name matching
  const myRawPOs = useMemo(() => {
    if (!Array.isArray(allSystemPOs) || !activeVendorId) return [];
    return allSystemPOs.filter(p => p.supplier_id === activeVendorId);
  }, [allSystemPOs, activeVendorId]);

  // Fetch real line items (material/quantity/unit price) for this supplier's POs
  useEffect(() => {
    const ids = myRawPOs.map(p => p.purchase_order_id).filter(id => id && !(id in itemsByPoId));
    if (ids.length === 0) return;
    let cancelled = false;
    Promise.all(ids.map(id => getPurchaseOrderItems(id).then(items => [id, items])))
      .then(results => {
        if (!cancelled) setItemsByPoId(prev => ({ ...prev, ...Object.fromEntries(results) }));
      });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [myRawPOs]);

  // Assemble the real PO + item data into the flat shape the rest of this page renders
  useEffect(() => {
    const merged = myRawPOs.map(p => {
      const items = itemsByPoId[p.purchase_order_id] || [];
      const primary = items[0];
      return {
        purchase_order_id: p.purchase_order_id,
        sales_order_id: p.sales_order_id,
        supplier_name: p.supplier_name,
        item_name: primary?.material_name || null,
        quantity: primary ? primary.quantity : null,
        unit_price: primary ? Number(primary.unit_price) : null,
        order_date: p.order_date,
        expected_delivery_date: p.expected_delivery_date,
        status: p.status,
        proposed_quantity: p.proposed_quantity,
        proposed_unit_price: p.proposed_unit_price,
        proposed_delivery_date: p.proposed_delivery_date,
        counter_proposal_notes: p.counter_proposal_notes || '',
        rejection_reason: p.rejection_reason
      };
    });

    merged.sort((a, b) => {
      const numA = parseInt((a.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;
      const numB = parseInt((b.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;
      return numB - numA;
    });

    setPurchaseOrders(merged);
  }, [myRawPOs, itemsByPoId]);

  const getCounterForm = (po) => {
    const poId = po.purchase_order_id;
    if (counterFormMap[poId]) return counterFormMap[poId];
    return {
      quantity: po.quantity ?? '',
      unit_price: po.unit_price ?? '',
      order_date: po.expected_delivery_date || '',
      notes: ''
    };
  };

  const updateCounterField = (poId, field, value) => {
    setCounterFormMap(prev => ({
      ...prev,
      [poId]: {
        ...getCounterForm({ purchase_order_id: poId }),
        [field]: value
      }
    }));
  };

  // Supplier Accept PO Action — real POST /supplier-interaction/orders/{id}/accept
  const handleSupplierAccept = async (po) => {
    const poId = po.purchase_order_id;
    try {
      await supplierAcceptPO(poId);
      fetchSystemPOs();
      window.dispatchEvent(new CustomEvent('mrip-purchase-order-created'));

      setActionSuccessMsg(`PO #${poId} accepted! Delivery confirmation sent to Procurement Admin.`);
      setTimeout(() => setActionSuccessMsg(''), 5000);

      getAuditLogs().then(rows => setAuditLogsList(rows || [])).catch(() => {});
    } catch (err) {
      console.error('Error accepting PO:', err);
    }
  };

  // Supplier Reject PO Action — real POST /supplier-interaction/orders/{id}/reject
  const handleSupplierReject = async (po) => {
    const poId = po.purchase_order_id;
    try {
      await supplierRejectPO(poId, 'Declined by supplier');
      fetchSystemPOs();
      window.dispatchEvent(new CustomEvent('mrip-purchase-order-created'));

      setActionSuccessMsg(`PO #${poId} rejected. Notification sent to Procurement Admin.`);
      setTimeout(() => setActionSuccessMsg(''), 5000);

      getAuditLogs().then(rows => setAuditLogsList(rows || [])).catch(() => {});
    } catch (err) {
      console.error('Error rejecting PO:', err);
    }
  };

  // Supplier Submit Counter Proposal — real POST /supplier-interaction/orders/{id}/counter-proposal
  const handleSupplierSubmitCounter = async (po) => {
    const poId = po.purchase_order_id;
    const form = getCounterForm(po);
    const revQty = form.quantity !== '' ? parseFloat(form.quantity) : null;
    const revPrice = form.unit_price !== '' ? parseFloat(form.unit_price) : null;

    try {
      await supplierCounterProposal(poId, {
        proposedQuantity: revQty,
        proposedUnitPrice: revPrice,
        proposedDeliveryDate: form.order_date || null,
        notes: form.notes
      });
      fetchSystemPOs();
      window.dispatchEvent(new CustomEvent('mrip-purchase-order-created'));

      setActiveCounterPoId(null);
      setActionSuccessMsg(`Counter proposal for PO #${poId} submitted to Procurement Admin for review.`);
      setTimeout(() => setActionSuccessMsg(''), 5000);

      getAuditLogs().then(rows => setAuditLogsList(rows || [])).catch(() => {});
    } catch (err) {
      console.error('Error submitting counter proposal:', err);
    }
  };

  // Real-data-only cost formatter — 'N/A' when the PO has no linked line item yet, never a guessed price
  const formatPOCost = (po) => (po.quantity != null && po.unit_price != null)
    ? `$${(po.quantity * po.unit_price).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
    : 'N/A';
  const formatPOQty = (po) => po.quantity != null ? po.quantity.toLocaleString() : 'N/A';
  const formatPOUnitPrice = (po) => po.unit_price != null ? `$${po.unit_price.toFixed(2)}/unit` : 'N/A';

  // Single status → badge mapping used everywhere on this page — red/orange/green
  // only (tag-danger/tag-warning/tag-success), matching the admin dashboard's
  // status badges instead of each table inventing its own color pairs.
  const STATUS_BADGE_CLASS = {
    'Accepted': 'tag-success',
    'Delivered': 'tag-success',
    'Completed': 'tag-success',
    'Counter Proposed': 'tag-warning',
    'Pending': 'tag-warning',
    'Rejected': 'tag-danger'
  };
  const STATUS_DISPLAY_TEXT = {
    'Accepted': 'Confirmed',
    'Delivered': 'Delivered',
    'Completed': 'Delivered',
    'Counter Proposed': 'Counter Proposed',
    'Pending': 'Pending Confirmation',
    'Rejected': 'Rejected'
  };
  const getStatusBadge = (status) => ({
    cls: STATUS_BADGE_CLASS[status] || 'tag-warning',
    text: STATUS_DISPLAY_TEXT[status] || status
  });

  // Filtered & Sorted POs logic
  const filteredPOs = purchaseOrders.filter(p => {
    const matchesStatus =
      statusFilter === 'All'
        ? true
        : statusFilter === 'Pending'
        ? p.status === 'Counter Proposed' || p.status === 'Pending'
        : p.status === statusFilter;

    const query = searchQuery.toLowerCase();
    const matchesQuery =
      !searchQuery ||
      p.purchase_order_id?.toLowerCase().includes(query) ||
      p.sales_order_id?.toLowerCase().includes(query) ||
      p.item_name?.toLowerCase().includes(query) ||
      p.counter_proposal_notes?.toLowerCase().includes(query);

    return matchesStatus && matchesQuery;
  }).sort((a, b) => {
    const costA = (parseFloat(a.quantity) || 0) * (parseFloat(a.unit_price) || 0);
    const costB = (parseFloat(b.quantity) || 0) * (parseFloat(b.unit_price) || 0);
    const numA = parseInt((a.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;
    const numB = parseInt((b.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;

    if (sortBy === 'oldest') return numA - numB;
    if (sortBy === 'highest_cost') return costB - costA;
    if (sortBy === 'lowest_cost') return costA - costB;
    return numB - numA;
  });

  const totalPages = Math.max(1, Math.ceil(filteredPOs.length / pageSize));
  const startIndex = (currentPage - 1) * pageSize;
  const paginatedPOs = filteredPOs.slice(startIndex, startIndex + pageSize);

  // Performance Tab Filtered & Sorted POs logic
  const filteredPerfPOs = purchaseOrders.filter(p => {
    const matchesStatus =
      perfStatusFilter === 'All'
        ? true
        : perfStatusFilter === 'Pending'
        ? p.status === 'Counter Proposed' || p.status === 'Pending'
        : perfStatusFilter === 'Accepted'
        ? p.status === 'Accepted' || p.status === 'Confirmed'
        : p.status === perfStatusFilter;

    const query = perfSearchQuery.toLowerCase();
    const matchesQuery =
      !perfSearchQuery ||
      p.purchase_order_id?.toLowerCase().includes(query) ||
      p.sales_order_id?.toLowerCase().includes(query) ||
      p.item_name?.toLowerCase().includes(query);

    return matchesStatus && matchesQuery;
  }).sort((a, b) => {
    const costA = (parseFloat(a.quantity) || 0) * (parseFloat(a.unit_price) || 0);
    const costB = (parseFloat(b.quantity) || 0) * (parseFloat(b.unit_price) || 0);
    const numA = parseInt((a.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;
    const numB = parseInt((b.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;

    if (perfSortBy === 'oldest') return numA - numB;
    if (perfSortBy === 'highest_cost') return costB - costA;
    if (perfSortBy === 'lowest_cost') return costA - costB;
    return numB - numA;
  });

  const perfTotalPages = Math.max(1, Math.ceil(filteredPerfPOs.length / pageSize));
  const perfStartIndex = (perfCurrentPage - 1) * pageSize;
  const paginatedPerfPOs = filteredPerfPOs.slice(perfStartIndex, perfStartIndex + pageSize);

  // History Tab Filtered & Sorted Audit Logs logic
  const filteredHistoryLogs = (auditLogsList.length > 0 ? auditLogsList : []).filter(log => {
    const targetVendor = (activeVendorName || '').toLowerCase();
    const logDetails = (log.details || '').toLowerCase();
    const logUser = (log.user || '').toLowerCase();
    const logCat = (log.category || '').toLowerCase();

    // Match if log category is Purchase Orders or Suppliers, or mentions active vendor
    const matchesVendorOrPO =
      logCat.includes('purchase') ||
      logCat.includes('supplier') ||
      logDetails.includes(targetVendor) ||
      logUser.includes(targetVendor);

    if (!matchesVendorOrPO) return false;

    const matchesStatus =
      historyStatusFilter === 'All'
        ? true
        : historyStatusFilter === 'Pending'
        ? log.action?.toLowerCase().includes('counter') || log.action?.toLowerCase().includes('pending')
        : historyStatusFilter === 'Accepted'
        ? log.action?.toLowerCase().includes('accept') || log.action?.toLowerCase().includes('approved')
        : log.action?.toLowerCase().includes('deliver') || log.action?.toLowerCase().includes('complete') || log.action?.toLowerCase().includes('reject');

    const query = historySearchQuery.toLowerCase();
    const matchesQuery =
      !historySearchQuery ||
      log.id?.toLowerCase().includes(query) ||
      log.action?.toLowerCase().includes(query) ||
      log.details?.toLowerCase().includes(query) ||
      log.timestamp?.toLowerCase().includes(query);

    return matchesStatus && matchesQuery;
  }).sort((a, b) => {
    if (historySortBy === 'oldest') return new Date(a.timestamp || 0) - new Date(b.timestamp || 0);
    return new Date(b.timestamp || 0) - new Date(a.timestamp || 0);
  });

  const historyTotalPages = Math.max(1, Math.ceil((filteredHistoryLogs.length || 1) / pageSize));
  const historyStartIndex = (historyCurrentPage - 1) * pageSize;
  const paginatedHistoryLogs = filteredHistoryLogs.slice(historyStartIndex, historyStartIndex + pageSize);

  const pendingPOs = purchaseOrders.filter(p => p.status === 'Counter Proposed' || p.status === 'Pending');
  const acceptedPOs = purchaseOrders.filter(p => p.status === 'Accepted' || p.status === 'Delivered' || p.status === 'Completed');

  const totalUnitsSupplied = purchaseOrders.reduce((acc, curr) => acc + (parseFloat(curr.quantity) || 0), 0);
  const totalContractValue = purchaseOrders.reduce((acc, curr) => acc + ((parseFloat(curr.quantity) || 0) * (parseFloat(curr.unit_price) || 0)), 0);

  return (
    <div style={{ padding: '0.75rem 1rem', maxWidth: '1280px', margin: '0 auto' }}>

      {/* Action Success Alert Banner */}
      {actionSuccessMsg && (
        <div style={{ background: '#ECFDF5', border: '1px solid #10B981', color: '#065F46', padding: '0.75rem 1.1rem', borderRadius: '8px', fontWeight: 700, fontSize: '0.88rem', marginBottom: '1rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span>{actionSuccessMsg}</span>
          <button type="button" onClick={() => setActionSuccessMsg('')} style={{ background: 'none', border: 'none', color: '#065F46', cursor: 'pointer', fontSize: '1.1rem', fontWeight: 900 }}>&times;</button>
        </div>
      )}

      {/* TAB 1: OVERVIEW DASHBOARD */}
      {(activeTab === 'overview' || activeTab === 'supplier_overview') && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>

          {/* 4 KPI Metric Cards */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem' }}>

            <div className="rent-card" style={{ padding: '1.1rem 1.25rem' }}>
              <div style={{ fontSize: '0.76rem', fontWeight: 700, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.04em' }}>Assigned POs</div>
              <div style={{ fontSize: '1.85rem', fontWeight: 900, color: '#0F172A', marginTop: '0.25rem', lineHeight: 1 }}>{purchaseOrders.length}</div>
              <div style={{ fontSize: '0.76rem', fontWeight: 600, color: '#64748B', marginTop: '0.35rem' }}>Active purchase contracts</div>
            </div>

            <div className="rent-card" style={{ padding: '1.1rem 1.25rem' }}>
              <div style={{ fontSize: '0.76rem', fontWeight: 700, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.04em' }}>Awaiting Decision</div>
              <div style={{ fontSize: '1.85rem', fontWeight: 900, color: '#0F172A', marginTop: '0.25rem', lineHeight: 1 }}>{pendingPOs.length}</div>
              <div style={{ fontSize: '0.76rem', fontWeight: 600, color: '#64748B', marginTop: '0.35rem' }}>{pendingPOs.length > 0 ? 'Counter proposals pending' : 'All contracts resolved'}</div>
            </div>

            <div className="rent-card" style={{ padding: '1.1rem 1.25rem' }}>
              <div style={{ fontSize: '0.76rem', fontWeight: 700, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.04em' }}>Confirmed / Delivered</div>
              <div style={{ fontSize: '1.85rem', fontWeight: 900, color: '#0F172A', marginTop: '0.25rem', lineHeight: 1 }}>{acceptedPOs.length}</div>
              <div style={{ fontSize: '0.76rem', fontWeight: 600, color: '#64748B', marginTop: '0.35rem' }}>Accepted or delivered</div>
            </div>

            <div className="rent-card" style={{ padding: '1.1rem 1.25rem' }}>
              <div style={{ fontSize: '0.76rem', fontWeight: 700, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.04em' }}>Total Material Volume</div>
              <div style={{ fontSize: '1.85rem', fontWeight: 900, color: '#0F172A', marginTop: '0.25rem', lineHeight: 1 }}>{totalUnitsSupplied.toLocaleString()}</div>
              <div style={{ fontSize: '0.76rem', fontWeight: 600, color: '#64748B', marginTop: '0.35rem' }}>Total value: ${totalContractValue.toLocaleString(undefined, { minimumFractionDigits: 2 })}</div>
            </div>

          </div>

          {/* Core Dashboard Grid (2 Columns) */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '1.25rem' }}>

            {/* Left Card: Recent Contracts Activity */}
            <div className="rent-card" style={{ padding: '1.25rem 1.4rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem', borderBottom: '1px solid #F1F5F9', paddingBottom: '0.6rem' }}>
                <h4 style={{ fontSize: '1rem', fontWeight: 800, color: '#0F172A', margin: 0 }}>
                  Assigned Contracts Overview
                </h4>
                <button
                  type="button"
                  onClick={() => setActiveSubTab('orders')}
                  style={{ background: 'none', border: 'none', color: '#0284C7', fontSize: '0.82rem', fontWeight: 800, cursor: 'pointer' }}
                >
                  View All ({purchaseOrders.length}) →
                </button>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                {purchaseOrders.slice(0, 5).map((po) => {
                  const badge = getStatusBadge(po.status);
                  return (
                    <div key={po.purchase_order_id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', background: '#F8FAFC', borderRadius: '8px', border: '1px solid #E2E8F0', fontSize: '0.82rem' }}>
                      <div>
                        <strong style={{ color: '#0F172A', fontSize: '0.86rem' }}>{po.purchase_order_id.startsWith('PO') ? po.purchase_order_id : `PO#${po.purchase_order_id}`}</strong>
                        <span style={{ color: '#64748B', marginLeft: '0.4rem' }}>{po.sales_order_id}</span>
                        <span style={{ display: 'block', fontSize: '0.75rem', color: '#64748B', marginTop: '0.1rem' }}>{po.item_name || 'Item details unavailable'}</span>
                      </div>
                      <div style={{ textAlign: 'right' }}>
                        <strong style={{ color: '#0F172A', display: 'block' }}>{formatPOCost(po)}</strong>
                        <span className={`tag-badge ${badge.cls}`} style={{ fontSize: '0.72rem', fontWeight: 700, marginTop: '0.2rem', display: 'inline-block' }}>
                          {badge.text}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Right Card: Quick Operations & SLA Command Center */}
            <div className="rent-card" style={{ padding: '1.25rem 1.4rem' }}>
              <div style={{ marginBottom: '0.85rem', borderBottom: '1px solid #F1F5F9', paddingBottom: '0.6rem' }}>
                <h4 style={{ fontSize: '1rem', fontWeight: 800, color: '#0F172A', margin: 0 }}>
                  Supplier Operations Center
                </h4>
                <p style={{ fontSize: '0.78rem', color: '#64748B', marginTop: '0.15rem', margin: 0 }}>
                  Quick portal actions and quality SLA status metrics.
                </p>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                <button
                  type="button"
                  onClick={() => setActiveSubTab('orders')}
                  style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.75rem 1rem', background: '#F0F9FF', border: '1px solid #BAE6FD', borderRadius: '8px', cursor: 'pointer', textAlign: 'left' }}
                >
                  <div>
                    <div style={{ fontSize: '0.86rem', fontWeight: 800, color: '#0369A1' }}>Manage Purchase Orders</div>
                    <div style={{ fontSize: '0.76rem', color: '#0284C7', marginTop: '0.1rem' }}>Acknowledge orders, edit terms, or submit counter proposals</div>
                  </div>
                  <span style={{ fontWeight: 900, color: '#0369A1', fontSize: '1.1rem' }}>→</span>
                </button>

                <button
                  type="button"
                  onClick={() => setActiveSubTab('performance')}
                  style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.75rem 1rem', background: '#ECFDF5', border: '1px solid #A7F3D0', borderRadius: '8px', cursor: 'pointer', textAlign: 'left' }}
                >
                  <div>
                    <div style={{ fontSize: '0.86rem', fontWeight: 800, color: '#065F46' }}>Supplier Performance & Quality</div>
                    <div style={{ fontSize: '0.76rem', color: '#059669', marginTop: '0.1rem' }}>Inspect your live Trust Score rating and order volume</div>
                  </div>
                  <span style={{ fontWeight: 900, color: '#065F46', fontSize: '1.1rem' }}>→</span>
                </button>

                <button
                  type="button"
                  onClick={() => setActiveSubTab('history')}
                  style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.75rem 1rem', background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '8px', cursor: 'pointer', textAlign: 'left' }}
                >
                  <div>
                    <div style={{ fontSize: '0.86rem', fontWeight: 800, color: '#334155' }}>Audit Activity Log</div>
                    <div style={{ fontSize: '0.76rem', color: '#64748B', marginTop: '0.1rem' }}>View chronological history of all contract events</div>
                  </div>
                  <span style={{ fontWeight: 900, color: '#475569', fontSize: '1.1rem' }}>→</span>
                </button>
              </div>
            </div>

          </div>

        </div>
      )}

      {/* TAB 2: PURCHASE ORDERS */}
      {(activeTab === 'orders' || activeTab === 'supplier_orders') && (
        <div className="rent-card" style={{ padding: '1rem 1.25rem', background: '#FFFFFF', border: '1px solid var(--border-light)', borderRadius: '10px' }}>
          {/* Filter Bar with Search, Status Filter, and Sort */}
          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', marginBottom: '0.85rem', background: '#F8FAFC', padding: '0.65rem 0.85rem', borderRadius: '8px', border: '1px solid #E2E8F0', flexWrap: 'wrap' }}>
            
            {/* Search Input */}
            <div style={{ flex: 1, minWidth: '220px' }}>
              <input
                type="text"
                placeholder="Search by PO ID, Sales Order, or Item..."
                value={searchQuery}
                onChange={(e) => { setSearchQuery(e.target.value); setCurrentPage(1); }}
                style={{
                  width: '100%', padding: '0.4rem 0.75rem', fontSize: '0.82rem',
                  borderRadius: '6px', border: '1px solid #CBD5E1', outline: 'none'
                }}
              />
            </div>

            {/* Status Filter */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: '#475569' }}>Status:</span>
              <select
                value={statusFilter}
                onChange={(e) => { setStatusFilter(e.target.value); setCurrentPage(1); }}
                style={{
                  padding: '0.4rem 0.65rem', fontSize: '0.82rem', borderRadius: '6px',
                  border: '1px solid #CBD5E1', background: 'white', fontWeight: 700, cursor: 'pointer', color: '#0F172A'
                }}
              >
                <option value="All">All Statuses ({purchaseOrders.length})</option>
                <option value="Pending">Pending Confirmation ({pendingPOs.length})</option>
                <option value="Accepted">Confirmed / Accepted</option>
                <option value="Counter Proposed">Counter Proposed</option>
                <option value="Delivered">Delivered / Closed</option>
              </select>
            </div>

            {/* Sort By */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: '#475569' }}>Sort:</span>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                style={{
                  padding: '0.4rem 0.65rem', fontSize: '0.82rem', borderRadius: '6px',
                  border: '1px solid #CBD5E1', background: 'white', fontWeight: 700, cursor: 'pointer', color: '#0F172A'
                }}
              >
                <option value="newest">Newest First</option>
                <option value="oldest">Oldest First</option>
                <option value="highest_cost">Highest Cost</option>
                <option value="lowest_cost">Lowest Cost</option>
              </select>
            </div>

            {/* Reset Filters */}
            {(searchQuery || statusFilter !== 'All' || sortBy !== 'newest') && (
              <button
                type="button"
                onClick={() => { setSearchQuery(''); setStatusFilter('All'); setSortBy('newest'); setCurrentPage(1); }}
                style={{
                  padding: '0.4rem 0.65rem', fontSize: '0.78rem', color: '#64748B',
                  border: '1px solid #CBD5E1', borderRadius: '6px', background: 'white',
                  fontWeight: 700, cursor: 'pointer'
                }}
              >
                Reset Filters
              </button>
            )}
          </div>

          {/* Purchase Orders Directory Table — matches the admin dashboard's sticky-column grid-table */}
          <div className="table-wrapper" style={{ margin: 0, border: '1px solid #E5E7EB', borderRadius: '8px', overflowX: 'auto' }}>
            <table className="grid-table" style={{ width: '100%', minWidth: '900px' }}>
              <thead>
                <tr>
                  <th style={{ position: 'sticky', left: 0, zIndex: 3, background: '#F9FAFB', paddingLeft: '1.25rem', minWidth: '100px' }}>PO ID</th>
                  <th style={{ position: 'sticky', left: '100px', zIndex: 3, background: '#F9FAFB', minWidth: '200px', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>SALES ORDER &amp; ITEM</th>
                  <th style={{ minWidth: '150px' }}>QUANTITY &amp; UNIT PRICE</th>
                  <th style={{ minWidth: '120px' }}>TOTAL COST</th>
                  <th style={{ minWidth: '130px' }}>STATUS</th>
                  <th style={{ minWidth: '220px', textAlign: 'right', paddingRight: '1.25rem' }}>ACTIONS</th>
                </tr>
              </thead>
              <tbody>
                {paginatedPOs.length === 0 ? (
                  <tr>
                    <td colSpan="6" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)', fontSize: '13px' }}>
                      No purchase orders found.
                    </td>
                  </tr>
                ) : (
                  paginatedPOs.map((po) => {
                    const poId = po.purchase_order_id;
                    const isShowForm = activeCounterPoId === poId;
                    const counterForm = getCounterForm(po);
                    const totalCost = (parseFloat(counterForm.quantity) || 0) * (parseFloat(counterForm.unit_price) || 0);

                    const badge = getStatusBadge(po.status);
                    const isAccepted = po.status === 'Accepted';
                    const isFinalDone = po.status === 'Delivered' || po.status === 'Completed' || po.status === 'Rejected';
                    const rowBg = isShowForm ? '#F8FAFC' : '#FFFFFF';

                    return (
                      <React.Fragment key={poId}>
                        <tr style={{ background: rowBg }}>
                          <td style={{ position: 'sticky', left: 0, zIndex: 2, background: rowBg, paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                            <code className="tag-code" style={{ background: '#F1F5F9', border: '1px solid #E2E8F0', color: '#334155' }}>
                              {poId.startsWith('PO') ? poId : `PO${poId}`}
                            </code>
                          </td>
                          <td style={{ position: 'sticky', left: '100px', zIndex: 2, background: rowBg, fontSize: '13px', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                            <strong style={{ color: '#0F172A', fontWeight: 700, display: 'block' }}>{po.sales_order_id}</strong>
                            <span style={{ fontSize: '0.75rem', fontWeight: 500, color: '#64748B' }}>{po.item_name || 'Item details unavailable'}</span>
                          </td>
                          <td style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                            {formatPOQty(po)} @ {formatPOUnitPrice(po)}
                          </td>
                          <td style={{ fontSize: '13px', fontWeight: 700, color: '#0F172A' }}>
                            {formatPOCost(po)}
                          </td>
                          <td>
                            <span className={`tag-badge ${badge.cls}`} style={{ fontSize: '0.74rem', fontWeight: 600 }}>
                              {badge.text}
                            </span>
                          </td>
                          <td style={{ textAlign: 'right', paddingRight: '1.25rem' }}>
                            {!isFinalDone ? (
                              <div style={{ display: 'flex', gap: '0.35rem', justifyContent: 'flex-end', alignItems: 'center' }}>
                                {!isAccepted && (
                                  <button
                                    type="button"
                                    onClick={() => handleSupplierAccept(po)}
                                    style={{ background: '#BAE6FD', color: '#0F172A', border: 'none', padding: '0.25rem 0.6rem', fontSize: '0.74rem', fontWeight: 800, borderRadius: '4px', cursor: 'pointer' }}
                                  >
                                    Accept
                                  </button>
                                )}
                                <button
                                  type="button"
                                  onClick={() => setActiveCounterPoId(isShowForm ? null : poId)}
                                  style={{ background: isShowForm ? '#F1F5F9' : '#FFFFFF', color: '#0F172A', border: '1px solid #CBD5E1', padding: '0.25rem 0.6rem', fontSize: '0.74rem', fontWeight: 800, borderRadius: '4px', cursor: 'pointer' }}
                                >
                                  {isShowForm ? 'Close' : isAccepted ? 'Edit Terms' : 'Counter'}
                                </button>
                                {!isAccepted && (
                                  <button
                                    type="button"
                                    onClick={() => handleSupplierReject(po)}
                                    style={{ background: '#FEF2F2', color: '#DC2626', border: '1px solid #FCA5A5', padding: '0.25rem 0.6rem', fontSize: '0.74rem', fontWeight: 800, borderRadius: '4px', cursor: 'pointer' }}
                                  >
                                    Reject
                                  </button>
                                )}
                              </div>
                            ) : (
                              <span style={{ fontSize: '0.76rem', fontWeight: 800, color: '#475569' }}>Closed</span>
                            )}
                          </td>
                        </tr>

                        {/* Inline Form Row when Counter/Edit is clicked */}
                        {isShowForm && (
                          <tr style={{ borderBottom: '1px solid #E2E8F0', background: '#F8FAFC' }}>
                            <td colSpan="6" style={{ padding: '0.75rem 1rem' }}>
                              <div style={{ background: '#FFFFFF', padding: '0.85rem 1rem', borderRadius: '6px', border: '1px solid #CBD5E1', display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                                <div style={{ fontSize: '0.8rem', fontWeight: 900, color: '#0F172A' }}>
                                  {isAccepted ? `Edit / Modify Accepted Terms for PO #${poId}` : `Submit Counter Proposal to Admin for PO #${poId}`}
                                </div>

                                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.65rem' }}>
                                  <div>
                                    <label style={{ fontSize: '0.74rem', fontWeight: 800, color: '#0F172A', display: 'block', marginBottom: '0.2rem' }}>Quantity</label>
                                    <input type="number" min="1" className="form-input" value={counterForm.quantity} onChange={(e) => updateCounterField(poId, 'quantity', e.target.value)} style={{ width: '100%', padding: '0.35rem 0.6rem', fontSize: '0.8rem' }} />
                                  </div>
                                  <div>
                                    <label style={{ fontSize: '0.74rem', fontWeight: 800, color: '#0F172A', display: 'block', marginBottom: '0.2rem' }}>Unit Price ($)</label>
                                    <input type="number" step="0.01" min="0.01" className="form-input" value={counterForm.unit_price} onChange={(e) => updateCounterField(poId, 'unit_price', e.target.value)} style={{ width: '100%', padding: '0.35rem 0.6rem', fontSize: '0.8rem' }} />
                                  </div>
                                  <div>
                                    <label style={{ fontSize: '0.74rem', fontWeight: 800, color: '#0F172A', display: 'block', marginBottom: '0.2rem' }}>Delivery Date</label>
                                    <input type="date" className="form-input" value={counterForm.order_date} onChange={(e) => updateCounterField(poId, 'order_date', e.target.value)} style={{ width: '100%', padding: '0.35rem 0.6rem', fontSize: '0.8rem' }} />
                                  </div>
                                  <div>
                                    <label style={{ fontSize: '0.74rem', fontWeight: 800, color: '#64748B', display: 'block', marginBottom: '0.2rem' }}>Total Cost</label>
                                    <div style={{ padding: '0.35rem 0.6rem', fontSize: '0.82rem', fontWeight: 900, color: '#0369A1', background: '#E0F2FE', borderRadius: '4px', border: '1px solid #BAE6FD' }}>
                                      ${totalCost.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                                    </div>
                                  </div>
                                </div>

                                <div>
                                  <label style={{ fontSize: '0.74rem', fontWeight: 800, color: '#0F172A', display: 'block', marginBottom: '0.2rem' }}>Proposal Notes / Vendor Reason</label>
                                  <input type="text" className="form-input" placeholder="e.g. Lead time extension due to backlog..." value={counterForm.notes} onChange={(e) => updateCounterField(poId, 'notes', e.target.value)} style={{ width: '100%', padding: '0.35rem 0.65rem', fontSize: '0.8rem' }} />
                                </div>

                                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.4rem' }}>
                                  <button type="button" onClick={() => setActiveCounterPoId(null)} style={{ background: '#E2E8F0', color: '#0F172A', border: 'none', padding: '0.35rem 0.85rem', fontSize: '0.78rem', fontWeight: 800, borderRadius: '4px', cursor: 'pointer' }}>Cancel</button>
                                  <button type="button" onClick={() => handleSupplierSubmitCounter(po)} style={{ background: '#0369A1', color: '#FFFFFF', border: 'none', padding: '0.35rem 1rem', fontSize: '0.78rem', fontWeight: 900, borderRadius: '4px', cursor: 'pointer' }}>Submit Counter</button>
                                </div>
                              </div>
                            </td>
                          </tr>
                        )}
                      </React.Fragment>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {/* Clean Aligned Pagination Controls for Supplier Directory */}
          {filteredPOs.length > 0 && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid var(--border-color)', flexWrap: 'wrap', gap: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
                <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                  Showing <strong>{startIndex + 1}–{Math.min(startIndex + pageSize, filteredPOs.length)}</strong> of <strong>{filteredPOs.length}</strong> purchase orders
                </span>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.8rem', color: '#475569' }}>
                  <span style={{ fontWeight: 700 }}>Rows:</span>
                  <select
                    value={pageSize}
                    onChange={(e) => {
                      setPageSize(Number(e.target.value));
                      setCurrentPage(1);
                      setPerfCurrentPage(1);
                      setHistoryCurrentPage(1);
                    }}
                    style={{
                      padding: '0.25rem 0.5rem', fontSize: '0.8rem', borderRadius: '6px',
                      border: '1px solid #CBD5E1', background: '#FFFFFF', fontWeight: 700,
                      cursor: 'pointer', color: '#0F172A'
                    }}
                  >
                    <option value={5}>5</option>
                    <option value={10}>10</option>
                    <option value={20}>20</option>
                    <option value={50}>50</option>
                  </select>
                </div>
              </div>

              <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                <button
                  type="button"
                  className="btn-dark"
                  style={{ padding: '0.35rem 0.75rem', fontSize: '0.82rem', background: currentPage === 1 ? '#e2e8f0' : undefined, color: currentPage === 1 ? '#94a3b8' : undefined, cursor: currentPage === 1 ? 'not-allowed' : 'pointer' }}
                  disabled={currentPage === 1}
                  onClick={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
                >
                  ← Previous
                </button>
                <span style={{ fontSize: '0.84rem', fontWeight: 800, padding: '0 0.5rem', color: 'var(--black-primary)' }}>
                  Page {currentPage} of {totalPages}
                </span>
                <button
                  type="button"
                  className="btn-dark"
                  style={{ padding: '0.35rem 0.75rem', fontSize: '0.82rem', background: currentPage >= totalPages ? '#e2e8f0' : undefined, color: currentPage >= totalPages ? '#94a3b8' : undefined, cursor: currentPage >= totalPages ? 'not-allowed' : 'pointer' }}
                  disabled={currentPage >= totalPages}
                  onClick={() => setCurrentPage((prev) => Math.min(totalPages, prev + 1))}
                >
                  Next →
                </button>
              </div>
            </div>
          )}
        </div>
      )}





      {/* TAB 3: SUPPLIER PERFORMANCE */}
      {(activeTab === 'performance' || activeTab === 'supplier_performance') && (
        <div className="rent-card" style={{ padding: '1rem 1.15rem', background: '#FFFFFF', border: '1px solid var(--border-light)', borderRadius: '10px' }}>
          {/* Header */}
          <div style={{ marginBottom: '0.75rem', borderBottom: '1px solid #F1F5F9', paddingBottom: '0.5rem' }}>
            <h4 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--black-primary)', margin: 0 }}>
              Performance &amp; Trust Overview
            </h4>
            <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '0.1rem', margin: 0 }}>
              Supplier Trust Score rating and total material supply volume.
            </p>
          </div>

          {/* 2 Essential Metric Cards: Trust Score & Total Material Supplied */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1rem', marginBottom: '1.25rem' }}>
            <div style={{ background: '#F8FAFC', padding: '1.1rem 1.25rem', borderRadius: '8px', border: '1px solid #E2E8F0' }}>
              <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#64748B' }}>Supplier Trust Score</div>
              <div style={{ fontSize: '1.85rem', fontWeight: 900, color: supplierTrustScore != null && supplierTrustScore >= 95 ? '#059669' : '#D97706', marginTop: '0.2rem' }}>
                {supplierTrustScore != null ? `${supplierTrustScore.toFixed(1)} / 100` : 'N/A'}
              </div>
              <div style={{ fontSize: '0.78rem', color: supplierTrustScore != null && supplierTrustScore >= 95 ? '#059669' : '#D97706', fontWeight: 600, marginTop: '0.25rem' }}>
                {supplierTrustScore != null && supplierTrustScore >= 95 ? 'High Compliance Verified Supplier' : 'Verified Operations Vendor'}
              </div>
            </div>

            <div style={{ background: '#F8FAFC', padding: '1.1rem 1.25rem', borderRadius: '8px', border: '1px solid #E2E8F0' }}>
              <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#64748B' }}>Total Material Supplied</div>
              <div style={{ fontSize: '1.85rem', fontWeight: 900, color: '#0284C7', marginTop: '0.2rem' }}>
                {totalUnitsSupplied.toLocaleString()}
              </div>
              <div style={{ fontSize: '0.78rem', color: '#0369A1', fontWeight: 600, marginTop: '0.25rem' }}>
                Total Contract Value: ${totalContractValue.toLocaleString(undefined, { minimumFractionDigits: 2 })}
              </div>
            </div>
          </div>

          {/* Dynamic Order Performance Table */}
          <div>
            <h5 style={{ fontSize: '0.95rem', fontWeight: 800, color: '#0F172A', marginBottom: '0.65rem', marginTop: 0 }}>
              Assigned Orders Performance &amp; Quality Status
            </h5>

            {/* Filter Bar with Search, Status Filter, and Sort */}
            <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', marginBottom: '0.85rem', background: '#F8FAFC', padding: '0.65rem 0.85rem', borderRadius: '8px', border: '1px solid #E2E8F0', flexWrap: 'wrap' }}>
              
              {/* Search Input */}
              <div style={{ flex: 1, minWidth: '220px' }}>
                <input
                  type="text"
                  placeholder="Search by PO ID, Sales Order, or Item..."
                  value={perfSearchQuery}
                  onChange={(e) => { setPerfSearchQuery(e.target.value); setPerfCurrentPage(1); }}
                  style={{
                    width: '100%', padding: '0.4rem 0.75rem', fontSize: '0.82rem',
                    borderRadius: '6px', border: '1px solid #CBD5E1', outline: 'none'
                  }}
                />
              </div>

              {/* Status Filter */}
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                <span style={{ fontSize: '0.78rem', fontWeight: 700, color: '#475569' }}>Status:</span>
                <select
                  value={perfStatusFilter}
                  onChange={(e) => { setPerfStatusFilter(e.target.value); setPerfCurrentPage(1); }}
                  style={{
                    padding: '0.4rem 0.65rem', fontSize: '0.82rem', borderRadius: '6px',
                    border: '1px solid #CBD5E1', background: 'white', fontWeight: 700, cursor: 'pointer', color: '#0F172A'
                  }}
                >
                  <option value="All">All Statuses ({purchaseOrders.length})</option>
                  <option value="Pending">Pending Confirmation</option>
                  <option value="Accepted">Confirmed / Accepted</option>
                  <option value="Counter Proposed">Counter Proposed</option>
                  <option value="Delivered">Delivered / Closed</option>
                </select>
              </div>

              {/* Sort By */}
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                <span style={{ fontSize: '0.78rem', fontWeight: 700, color: '#475569' }}>Sort:</span>
                <select
                  value={perfSortBy}
                  onChange={(e) => setPerfSortBy(e.target.value)}
                  style={{
                    padding: '0.4rem 0.65rem', fontSize: '0.82rem', borderRadius: '6px',
                    border: '1px solid #CBD5E1', background: 'white', fontWeight: 700, cursor: 'pointer', color: '#0F172A'
                  }}
                >
                  <option value="newest">Newest First</option>
                  <option value="oldest">Oldest First</option>
                  <option value="highest_cost">Highest Cost</option>
                  <option value="lowest_cost">Lowest Cost</option>
                </select>
              </div>

              {/* Reset Filters */}
              {(perfSearchQuery || perfStatusFilter !== 'All' || perfSortBy !== 'newest') && (
                <button
                  type="button"
                  onClick={() => { setPerfSearchQuery(''); setPerfStatusFilter('All'); setPerfSortBy('newest'); setPerfCurrentPage(1); }}
                  style={{
                    padding: '0.4rem 0.65rem', fontSize: '0.78rem', color: '#64748B',
                    border: '1px solid #CBD5E1', borderRadius: '6px', background: 'white',
                    fontWeight: 700, cursor: 'pointer'
                  }}
                >
                  Reset Filters
                </button>
              )}
            </div>
            <div className="table-wrapper" style={{ margin: 0, border: '1px solid #E5E7EB', borderRadius: '8px', overflowX: 'auto' }}>
              <table className="grid-table" style={{ width: '100%', minWidth: '850px' }}>
                <thead>
                  <tr>
                    <th style={{ position: 'sticky', left: 0, zIndex: 3, background: '#F9FAFB', paddingLeft: '1.25rem', minWidth: '100px' }}>PO ID</th>
                    <th style={{ position: 'sticky', left: '100px', zIndex: 3, background: '#F9FAFB', minWidth: '120px', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>SALES ORDER</th>
                    <th style={{ minWidth: '220px' }}>DELIVERED ITEM</th>
                    <th style={{ minWidth: '100px' }}>QUANTITY</th>
                    <th style={{ minWidth: '120px' }}>TOTAL COST</th>
                    <th style={{ minWidth: '130px' }}>STATUS</th>
                  </tr>
                </thead>
                <tbody>
                  {paginatedPerfPOs.map((po) => {
                    const badge = getStatusBadge(po.status);
                    return (
                      <tr key={po.purchase_order_id} style={{ background: '#FFFFFF' }}>
                        <td style={{ position: 'sticky', left: 0, zIndex: 2, background: '#FFFFFF', paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                          <code className="tag-code" style={{ background: '#F1F5F9', border: '1px solid #E2E8F0', color: '#334155' }}>
                            {po.purchase_order_id.startsWith('PO') ? po.purchase_order_id : `PO${po.purchase_order_id}`}
                          </code>
                        </td>
                        <td style={{ position: 'sticky', left: '100px', zIndex: 2, background: '#FFFFFF', fontSize: '13px', fontWeight: 600, color: '#111827', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>{po.sales_order_id}</td>
                        <td style={{ fontSize: '13px', fontWeight: 600, color: '#0F172A' }}>{po.item_name || 'Item details unavailable'}</td>
                        <td style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}>{formatPOQty(po)}</td>
                        <td style={{ fontSize: '13px', fontWeight: 700, color: '#0F172A' }}>{formatPOCost(po)}</td>
                        <td>
                          <span className={`tag-badge ${badge.cls}`} style={{ fontSize: '0.74rem', fontWeight: 600 }}>
                            {badge.text}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Clean Aligned Pagination Controls for Performance Directory */}
            {purchaseOrders.length > 0 && (
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid var(--border-color)', flexWrap: 'wrap', gap: '0.75rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                    Showing <strong>{perfStartIndex + 1}–{Math.min(perfStartIndex + pageSize, purchaseOrders.length)}</strong> of <strong>{purchaseOrders.length}</strong> assigned orders
                  </span>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.8rem', color: '#475569' }}>
                    <span style={{ fontWeight: 700 }}>Rows:</span>
                    <select
                      value={pageSize}
                      onChange={(e) => {
                        setPageSize(Number(e.target.value));
                        setCurrentPage(1);
                        setPerfCurrentPage(1);
                        setHistoryCurrentPage(1);
                      }}
                      style={{
                        padding: '0.25rem 0.5rem', fontSize: '0.8rem', borderRadius: '6px',
                        border: '1px solid #CBD5E1', background: '#FFFFFF', fontWeight: 700,
                        cursor: 'pointer', color: '#0F172A'
                      }}
                    >
                      <option value={5}>5</option>
                      <option value={10}>10</option>
                      <option value={20}>20</option>
                      <option value={50}>50</option>
                    </select>
                  </div>
                </div>

                <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                  <button
                    type="button"
                    className="btn-dark"
                    style={{ padding: '0.35rem 0.75rem', fontSize: '0.82rem', background: perfCurrentPage === 1 ? '#e2e8f0' : undefined, color: perfCurrentPage === 1 ? '#94a3b8' : undefined, cursor: perfCurrentPage === 1 ? 'not-allowed' : 'pointer' }}
                    disabled={perfCurrentPage === 1}
                    onClick={() => setPerfCurrentPage((prev) => Math.max(1, prev - 1))}
                  >
                    ← Previous
                  </button>
                  <span style={{ fontSize: '0.84rem', fontWeight: 800, padding: '0 0.5rem', color: 'var(--black-primary)' }}>
                    Page {perfCurrentPage} of {perfTotalPages}
                  </span>
                  <button
                    type="button"
                    className="btn-dark"
                    style={{ padding: '0.35rem 0.75rem', fontSize: '0.82rem', background: perfCurrentPage >= perfTotalPages ? '#e2e8f0' : undefined, color: perfCurrentPage >= perfTotalPages ? '#94a3b8' : undefined, cursor: perfCurrentPage >= perfTotalPages ? 'not-allowed' : 'pointer' }}
                    disabled={perfCurrentPage >= perfTotalPages}
                    onClick={() => setPerfCurrentPage((prev) => Math.min(perfTotalPages, prev + 1))}
                  >
                    Next →
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 4: SUPPLIER HISTORY & AUDIT LOG */}
      {(activeTab === 'history' || activeTab === 'supplier_history') && (
        <div className="rent-card" style={{ padding: '1rem 1.25rem', background: '#FFFFFF', border: '1px solid var(--border-light)', borderRadius: '10px' }}>
          {/* Header */}
          <div style={{ marginBottom: '0.75rem', borderBottom: '1px solid #F1F5F9', paddingBottom: '0.5rem' }}>
            <h4 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--black-primary)', margin: 0 }}>
              Supplier History &amp; Audit Activity Log
            </h4>
            <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '0.1rem', margin: 0 }}>
              Complete chronological history of order acknowledgments, counter proposals, delivery completions, and contract events.
            </p>
          </div>

          {/* Filter Bar with Search, Status Filter, and Sort */}
          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', marginBottom: '0.85rem', background: '#F8FAFC', padding: '0.65rem 0.85rem', borderRadius: '8px', border: '1px solid #E2E8F0', flexWrap: 'wrap' }}>
            
            {/* Search Input */}
            <div style={{ flex: 1, minWidth: '220px' }}>
              <input
                type="text"
                placeholder="Search history by PO ID, Item, or Action..."
                value={historySearchQuery}
                onChange={(e) => { setHistorySearchQuery(e.target.value); setHistoryCurrentPage(1); }}
                style={{
                  width: '100%', padding: '0.4rem 0.75rem', fontSize: '0.82rem',
                  borderRadius: '6px', border: '1px solid #CBD5E1', outline: 'none'
                }}
              />
            </div>

            {/* Status Filter */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: '#475569' }}>Status:</span>
              <select
                value={historyStatusFilter}
                onChange={(e) => { setHistoryStatusFilter(e.target.value); setHistoryCurrentPage(1); }}
                style={{
                  padding: '0.4rem 0.65rem', fontSize: '0.82rem', borderRadius: '6px',
                  border: '1px solid #CBD5E1', background: 'white', fontWeight: 700, cursor: 'pointer', color: '#0F172A'
                }}
              >
                <option value="All">All Statuses ({purchaseOrders.length})</option>
                <option value="Pending">Pending / Counter Proposed</option>
                <option value="Accepted">Confirmed / Accepted</option>
                <option value="Delivered">Delivered / Closed</option>
              </select>
            </div>

            {/* Sort By */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: '#475569' }}>Sort:</span>
              <select
                value={historySortBy}
                onChange={(e) => setHistorySortBy(e.target.value)}
                style={{
                  padding: '0.4rem 0.65rem', fontSize: '0.82rem', borderRadius: '6px',
                  border: '1px solid #CBD5E1', background: 'white', fontWeight: 700, cursor: 'pointer', color: '#0F172A'
                }}
              >
                <option value="newest">Newest First</option>
                <option value="oldest">Oldest First</option>
              </select>
            </div>

            {/* Reset Filters */}
            {(historySearchQuery || historyStatusFilter !== 'All' || historySortBy !== 'newest') && (
              <button
                type="button"
                onClick={() => { setHistorySearchQuery(''); setHistoryStatusFilter('All'); setHistorySortBy('newest'); setHistoryCurrentPage(1); }}
                style={{
                  padding: '0.4rem 0.65rem', fontSize: '0.78rem', color: '#64748B',
                  border: '1px solid #CBD5E1', borderRadius: '6px', background: 'white',
                  fontWeight: 700, cursor: 'pointer'
                }}
              >
                Reset Filters
              </button>
            )}
          </div>

          {/* History Directory Table — matches the admin dashboard's sticky-column grid-table */}
          <div className="table-wrapper" style={{ margin: 0, border: '1px solid #E5E7EB', borderRadius: '8px', overflowX: 'auto' }}>
            <table className="grid-table" style={{ width: '100%', minWidth: '750px' }}>
              <thead>
                <tr>
                  <th style={{ position: 'sticky', left: 0, zIndex: 3, background: '#F9FAFB', paddingLeft: '1.25rem', minWidth: '220px' }}>EVENT / ACTION</th>
                  <th style={{ minWidth: '100px' }}>PO ID</th>
                  <th style={{ minWidth: '380px' }}>ACTIVITY DETAILS</th>
                  <th style={{ minWidth: '160px', textAlign: 'right', paddingRight: '1.25rem' }}>TIMESTAMP</th>
                </tr>
              </thead>
              <tbody>
                {paginatedHistoryLogs.length > 0 ? (
                  paginatedHistoryLogs.map((log) => (
                    <tr key={log.id} style={{ background: '#FFFFFF' }}>
                      <td style={{ position: 'sticky', left: 0, zIndex: 2, background: '#FFFFFF', paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 700, color: '#0F172A' }}>
                        {log.action}
                      </td>
                      <td style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                        <code className="tag-code" style={{ background: '#F1F5F9', border: '1px solid #E2E8F0', color: '#334155' }}>
                          {log.id}
                        </code>
                      </td>
                      <td style={{ fontSize: '13px', fontWeight: 500, color: '#374151', lineHeight: 1.5, whiteSpace: 'normal', wordBreak: 'break-word' }}>
                        {log.details}
                      </td>
                      <td style={{ textAlign: 'right', paddingRight: '1.25rem', color: '#64748B', fontWeight: 600, fontSize: '0.76rem', whiteSpace: 'nowrap' }}>
                        {log.timestamp}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan="4" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)', fontSize: '13px' }}>
                      No audit history log events recorded for this vendor.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {/* Clean Aligned Pagination Controls for History Directory */}
          {filteredHistoryLogs.length > 0 && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid var(--border-color)', flexWrap: 'wrap', gap: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
                <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                  Showing <strong>{historyStartIndex + 1}–{Math.min(historyStartIndex + pageSize, filteredHistoryLogs.length)}</strong> of <strong>{filteredHistoryLogs.length}</strong> history events
                </span>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.8rem', color: '#475569' }}>
                  <span style={{ fontWeight: 700 }}>Rows:</span>
                  <select
                    value={pageSize}
                    onChange={(e) => {
                      setPageSize(Number(e.target.value));
                      setCurrentPage(1);
                      setPerfCurrentPage(1);
                      setHistoryCurrentPage(1);
                    }}
                    style={{
                      padding: '0.25rem 0.5rem', fontSize: '0.8rem', borderRadius: '6px',
                      border: '1px solid #CBD5E1', background: '#FFFFFF', fontWeight: 700,
                      cursor: 'pointer', color: '#0F172A'
                    }}
                  >
                    <option value={5}>5</option>
                    <option value={10}>10</option>
                    <option value={20}>20</option>
                    <option value={50}>50</option>
                  </select>
                </div>
              </div>

              <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                <button
                  type="button"
                  className="btn-dark"
                  style={{ padding: '0.35rem 0.75rem', fontSize: '0.82rem', background: historyCurrentPage === 1 ? '#e2e8f0' : undefined, color: historyCurrentPage === 1 ? '#94a3b8' : undefined, cursor: historyCurrentPage === 1 ? 'not-allowed' : 'pointer' }}
                  disabled={historyCurrentPage === 1}
                  onClick={() => setHistoryCurrentPage((prev) => Math.max(1, prev - 1))}
                >
                  ← Previous
                </button>
                <span style={{ fontSize: '0.84rem', fontWeight: 800, padding: '0 0.5rem', color: 'var(--black-primary)' }}>
                  Page {historyCurrentPage} of {historyTotalPages}
                </span>
                <button
                  type="button"
                  className="btn-dark"
                  style={{ padding: '0.35rem 0.75rem', fontSize: '0.82rem', background: historyCurrentPage >= historyTotalPages ? '#e2e8f0' : undefined, color: historyCurrentPage >= historyTotalPages ? '#94a3b8' : undefined, cursor: historyCurrentPage >= historyTotalPages ? 'not-allowed' : 'pointer' }}
                  disabled={historyCurrentPage >= historyTotalPages}
                  onClick={() => setHistoryCurrentPage((prev) => Math.min(historyTotalPages, prev + 1))}
                >
                  Next →
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Simple Centered Info Guide Modal */}
      {showInfoGuide && (
        <div
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            width: '100vw',
            height: '100vh',
            background: 'rgba(15, 23, 42, 0.6)',
            backdropFilter: 'blur(3px)',
            display: 'flex',
            alignItems: 'center',
            justify: 'center',
            zIndex: 99999,
            padding: '1rem'
          }}
          onClick={() => setShowInfoGuide(false)}
        >
          <div
            style={{
              background: '#FFFFFF',
              borderRadius: '12px',
              width: '100%',
              maxWidth: '460px',
              padding: '1.5rem',
              border: '1px solid #E2E8F0',
              boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.15)',
              margin: 'auto'
            }}
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal Header */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', borderBottom: '1px solid #F1F5F9', paddingBottom: '0.65rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                <InfoCircleIcon size={22} color="#0F172A" />
                <h3 style={{ fontSize: '1.05rem', fontWeight: 900, color: '#0F172A', margin: 0 }}>
                  Purchase Order Guide
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setShowInfoGuide(false)}
                style={{
                  background: 'none',
                  border: 'none',
                  fontSize: '1.3rem',
                  fontWeight: 800,
                  color: '#64748B',
                  cursor: 'pointer',
                  lineHeight: 1
                }}
              >
                &times;
              </button>
            </div>

            {/* Simple Content */}
            <div style={{ fontSize: '0.85rem', color: '#334155', lineHeight: 1.6, display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '8px', padding: '0.85rem' }}>
                <strong style={{ color: '#0F172A', display: 'block', marginBottom: '0.4rem', fontSize: '0.83rem' }}>
                  Order Statuses:
                </strong>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem', fontSize: '0.8rem' }}>
                  <div><strong style={{ color: '#D97706' }}>Pending:</strong> Awaiting supplier review</div>
                  <div><strong style={{ color: '#B45309' }}>Counter Proposed:</strong> Supplier requested price/date change</div>
                  <div><strong style={{ color: '#059669' }}>Confirmed:</strong> Order accepted; production active</div>
                  <div><strong style={{ color: '#0284C7' }}>Delivered:</strong> Materials received at warehouse</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default SupplierDashboard;

