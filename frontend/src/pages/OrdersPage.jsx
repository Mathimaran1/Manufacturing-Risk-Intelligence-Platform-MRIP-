import React, { useEffect, useState, useRef } from 'react';
import { getSalesOrders, getProducts } from '../services/mripService';
import BOMTable from '../components/BOMTable';

const OrdersPage = ({ activeSOId, setActiveSOId, onOpenOrderModal }) => {
  const bomTableRef = useRef(null);
  const [orders, setOrders] = useState([]);
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);

  // Modal State for clicking (i) or clicking an Order Status badge
  const [statusInfoModal, setStatusInfoModal] = useState(null);
  const [showLegendModal, setShowLegendModal] = useState(false);

  const [pageSize, setPageSize] = useState(10);

  // Step 1: Load all Sales Orders from DB
  useEffect(() => {
    setLoading(true);
    getSalesOrders()
      .then((data) => {
        const sorted = Array.isArray(data) ? [...data] : [];

        sorted.sort((a, b) => {
          const numA = parseInt((a.sales_order_id || '').replace(/\D/g, ''), 10) || 0;
          const numB = parseInt((b.sales_order_id || '').replace(/\D/g, ''), 10) || 0;
          return numB - numA;
        });

        setOrders(sorted);

        // Pick selected order
        if (sorted.length > 0) {
          let found = null;
          if (activeSOId) {
            found = sorted.find((o) => o.sales_order_id === activeSOId);
          }
          const initialSO = found || sorted[0];
          setSelectedOrder(initialSO);
          if (setActiveSOId && initialSO.sales_order_id) {
            setActiveSOId(initialSO.sales_order_id);
          }
        }
      })
      .catch((err) => {
        console.error('Error loading sales orders:', err);
        setOrders([]);
        setSelectedOrder(null);
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  // Step 1b: Listen for new Sales Orders created in modal
  useEffect(() => {
    const handleNewOrderCreated = (e) => {
      const newOrder = e.detail;
      if (newOrder && newOrder.sales_order_id) {
        setOrders(prev => [newOrder, ...prev.filter(o => o.sales_order_id !== newOrder.sales_order_id)]);
        setSelectedOrder(newOrder);
        if (setActiveSOId) setActiveSOId(newOrder.sales_order_id);
      }
    };
    window.addEventListener('mrip-sales-order-created', handleNewOrderCreated);
    return () => window.removeEventListener('mrip-sales-order-created', handleNewOrderCreated);
  }, [setActiveSOId]);

  // Step 2: Load Products (for real unit pricing)
  useEffect(() => {
    getProducts()
      .then((productData) => setProducts(productData || []))
      .catch(() => setProducts([]));
  }, []);

  // Handle selecting an order for BOM inspection & smooth scrolling
  const handleSelectOrder = (order) => {
    setSelectedOrder(order);
    if (setActiveSOId) {
      setActiveSOId(order.sales_order_id);
    }
    setTimeout(() => {
      if (bomTableRef.current) {
        bomTableRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }, 50);
  };

  // Filter sales orders
  const filteredOrders = orders.filter((o) => {
    let matchesStatus = true;
    if (statusFilter === 'Pending') {
      matchesStatus = (o.status || '').toLowerCase().includes('pending') || o.status === 'Created';
    } else if (statusFilter === 'In Production') {
      matchesStatus = o.status === 'In Production' || o.status === 'Approved';
    } else if (statusFilter === 'Completed') {
      matchesStatus = o.status === 'Completed' || o.status === 'Delivered';
    }

    const q = searchQuery.toLowerCase();
    const custDisplay = (!o.customer_name || !isNaN(o.customer_name)) ? `Enterprise Client (${o.sales_order_id})` : o.customer_name;
    const matchesSearch =
      !searchQuery ||
      o.sales_order_id?.toLowerCase().includes(q) ||
      custDisplay.toLowerCase().includes(q) ||
      o.product_name?.toLowerCase().includes(q);

    return matchesStatus && matchesSearch;
  });

  const totalPages = Math.max(1, Math.ceil(filteredOrders.length / pageSize));
  const startIndex = (currentPage - 1) * pageSize;
  const paginatedOrders = filteredOrders.slice(startIndex, startIndex + pageSize);

  const activeProductNameToPass = selectedOrder?.product_name || 'Desk';

  const activeProduct = selectedOrder
    ? products.find(p => p.product_id === selectedOrder.product_id) ||
      products.find(p => p.product_name === selectedOrder.product_name)
    : null;
  const activeUnitPrice = activeProduct?.unit_price ?? null;

  // Helper to open status detail modal
  const openStatusInfo = (order, e) => {
    e.stopPropagation();
    setStatusInfoModal(order);
  };

  // Explanation map per status
  const getStatusExplanation = (status) => {
    const s = (status || '').toLowerCase();
    if (s.includes('pending')) {
      return {
        title: 'Pending Supplier Confirmation',
        badgeClass: 'tag-warning',
        summary: 'Raw material purchase orders are awaiting supplier acceptance or warehouse delivery.',
        details: [
          'Order created and Bill of Materials (BOM) requirement generated.',
          'Raw material shortages exist and require active Purchase Orders with pre-qualified suppliers.',
          'Once suppliers accept POs and deliver materials to the warehouse dock, the order moves automatically to "In Production".'
        ]
      };
    }
    if (s.includes('production') || s.includes('approved')) {
      return {
        title: 'In Production (Assembly Active)',
        badgeClass: 'tag-success',
        summary: 'All raw materials are allocated and reserved in warehouse stock.',
        details: [
          '100% of Bill of Materials (BOM) items are present in factory stock.',
          'Assembly line manufacturing is currently in progress.',
          'Final QA inspection will be performed before completion.'
        ]
      };
    }
    return {
      title: 'Completed & Delivered',
      badgeClass: 'tag-success',
      summary: 'Manufacturing, testing, and delivery are 100% finished.',
      details: [
        'Finished goods passed factory quality assurance tests.',
        'Items dispatched to customer and invoice finalized.',
        'Order closed with zero active bottleneck delays.'
      ]
    };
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
                  Sales Order Status Definitions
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
                <span style={{ background: '#E0F2FE', color: '#0369A1', fontWeight: 800, padding: '0.25rem 0.65rem', borderRadius: '9999px', fontSize: '0.75rem', whiteSpace: 'nowrap', width: '125px', textAlign: 'center' }}>
                  Pending Supplier
                </span>
                <span style={{ fontSize: '0.82rem', color: '#475569', fontWeight: 600, lineHeight: 1.4 }}>
                  Awaiting raw material vendor confirmation & warehouse delivery.
                </span>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', background: '#F8FAFC', padding: '0.75rem 0.95rem', borderRadius: '10px', border: '1px solid #E2E8F0' }}>
                <span style={{ background: '#DCFCE7', color: '#166534', fontWeight: 800, padding: '0.25rem 0.65rem', borderRadius: '9999px', fontSize: '0.75rem', whiteSpace: 'nowrap', width: '125px', textAlign: 'center' }}>
                  In Production
                </span>
                <span style={{ fontSize: '0.82rem', color: '#475569', fontWeight: 600, lineHeight: 1.4 }}>
                  Raw materials 100% allocated & assembly manufacturing active.
                </span>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', background: '#F8FAFC', padding: '0.75rem 0.95rem', borderRadius: '10px', border: '1px solid #E2E8F0' }}>
                <span style={{ background: '#F1F5F9', color: '#475569', fontWeight: 800, padding: '0.25rem 0.65rem', borderRadius: '9999px', fontSize: '0.75rem', whiteSpace: 'nowrap', width: '125px', textAlign: 'center' }}>
                  Completed
                </span>
                <span style={{ fontSize: '0.82rem', color: '#475569', fontWeight: 600, lineHeight: 1.4 }}>
                  Factory manufacturing & QA finished. Order closed.
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Sales Orders Table Card */}
      <div className="rent-card" style={{ marginBottom: '2rem', padding: '1.25rem 1.4rem' }}>
        {/* Reference Design Integrated Gray Filter Bar */}
        <div className="filter-bar-gray">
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
                <option value="All">All ({orders.length})</option>
                <option value="Pending">Pending ({orders.filter(o => (o.status || '').toLowerCase().includes('pending') || o.status === 'Created').length})</option>
                <option value="In Production">In Production ({orders.filter(o => o.status === 'In Production' || o.status === 'Approved').length})</option>
                <option value="Completed">Completed ({orders.filter(o => o.status === 'Completed' || o.status === 'Delivered').length})</option>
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

        <div className="table-wrapper" style={{ margin: 0, border: '1px solid #E5E7EB', borderRadius: '8px' }}>
          <table className="grid-table">
            <thead>
              <tr>
                <th style={{ paddingLeft: '1.25rem', width: '100px' }}>ID</th>
                <th>Title</th>
                <th>Product Name</th>
                <th>Quantity</th>
                <th>Date and Time</th>
                <th>Status</th>
                <th style={{ paddingRight: '1.25rem', textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan="7" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                    Loading Sales Orders...
                  </td>
                </tr>
              ) : paginatedOrders.length === 0 ? (
                <tr>
                  <td colSpan="7" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                    No sales orders found matching '{searchQuery}' ({statusFilter}).
                  </td>
                </tr>
              ) : (
                paginatedOrders.map((o) => {
                  const statusInfo = getStatusExplanation(o.status);
                  // Clean up customer name if numeric or missing
                  const customerDisplay = (!o.customer_name || !isNaN(o.customer_name)) ? `Enterprise Client (${o.sales_order_id})` : o.customer_name;

                  return (
                    <tr
                      key={o.sales_order_id}
                      style={{
                        background: selectedOrder?.sales_order_id === o.sales_order_id ? '#F0F9FF' : undefined
                      }}
                    >
                      <td style={{ paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                        {o.sales_order_id}
                      </td>
                      <td style={{ fontSize: '13px', fontWeight: 400, color: '#374151', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        {customerDisplay}
                      </td>
                      <td style={{ fontSize: '13px', fontWeight: 400, color: '#374151', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        {o.product_name}
                      </td>
                      <td style={{ fontSize: '13px', fontWeight: 400, color: '#374151' }}>
                        {(o.order_quantity || 100).toLocaleString()}
                      </td>
                      <td style={{ fontSize: '13px', fontWeight: 400, color: '#475569' }}>
                        {o.order_date ? new Date(o.order_date).toLocaleDateString() : 'Today'}
                      </td>
                      <td>
                        <span className={`tag-badge ${statusInfo.badgeClass}`} style={{ fontSize: '0.74rem', fontWeight: 600 }}>
                          {o.status === 'Approved' || o.status === 'In Production'
                            ? 'In Production'
                            : o.status === 'Pending' || o.status === 'Created' || o.status === 'Pending Supplier'
                            ? 'Pending'
                            : o.status === 'Delivered' || o.status === 'Completed'
                            ? 'Completed'
                            : o.status}
                        </span>
                      </td>
                      <td style={{ paddingRight: '1.25rem', textAlign: 'right' }}>
                        <button
                          type="button"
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
                          onClick={() => handleSelectOrder(o)}
                        >
                          Inspect BOM →
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Modern Enterprise Table Pagination Bar */}
        {filteredOrders.length > 0 && (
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
              Showing <strong>{startIndex + 1}–{Math.min(startIndex + pageSize, filteredOrders.length)}</strong> of <strong>{filteredOrders.length}</strong> row(s) selected.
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
                  onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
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
                  onClick={() => setCurrentPage(prev => Math.min(totalPages, prev + 1))}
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

      {/* BOM Table Section with Auto-Scroll Target */}
      <div ref={bomTableRef} style={{ scrollMarginTop: '1.5rem' }}>
        <BOMTable
          productId={selectedOrder?.product_id}
          productName={selectedOrder?.product_name || activeProductNameToPass}
          orderQuantity={selectedOrder?.order_quantity || 10}
          orderStatus={selectedOrder?.status || ''}
          unitPrice={activeUnitPrice}
        />
      </div>

      {/* Single Order Status Details Modal (when clicking (i) or clicking any order status badge) */}
      {statusInfoModal && (
        <div className="modal-backdrop" onClick={() => setStatusInfoModal(null)}>
          <div
            className="rent-card"
            style={{ maxWidth: '520px', width: '90%', margin: 'auto', zIndex: 1100 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', borderBottom: '1px solid var(--border-light)', paddingBottom: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <span style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: '24px', height: '24px', borderRadius: '50%', background: 'var(--black-primary)', color: 'white', fontSize: '0.75rem', fontWeight: 800 }}>i</span>
                <h3 style={{ fontSize: '1.15rem', fontWeight: 900, color: 'var(--black-primary)' }}>
                  Status Detail: {statusInfoModal.sales_order_id}
                </h3>
              </div>
              <button
                type="button"
                style={{ background: 'none', border: 'none', fontSize: '1.4rem', cursor: 'pointer', fontWeight: 700 }}
                onClick={() => setStatusInfoModal(null)}
              >
                &times;
              </button>
            </div>

            <div style={{ marginBottom: '1.25rem' }}>
              <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginBottom: '0.75rem' }}>
                <span style={{ fontSize: '0.88rem', color: 'var(--text-muted)', fontWeight: 700 }}>Current Status:</span>
                <span className={`tag-badge ${getStatusExplanation(statusInfoModal.status).badgeClass}`} style={{ fontSize: '0.85rem' }}>
                  {statusInfoModal.status}
                </span>
              </div>

              <div style={{ background: 'var(--sky-blue-light)', padding: '0.85rem 1rem', borderRadius: '10px', border: '1px solid var(--sky-blue-border)', marginBottom: '1rem' }}>
                <div style={{ fontSize: '0.88rem', fontWeight: 800, color: 'var(--black-primary)', marginBottom: '0.25rem' }}>
                  {getStatusExplanation(statusInfoModal.status).title}
                </div>
                <div style={{ fontSize: '0.85rem', color: 'var(--black-primary)' }}>
                  {getStatusExplanation(statusInfoModal.status).summary}
                </div>
              </div>

              <div style={{ fontSize: '0.85rem', color: 'var(--black-primary)', fontWeight: 800, marginBottom: '0.4rem' }}>
                Order Summary Breakdown:
              </div>
              <ul style={{ paddingLeft: '1.25rem', fontSize: '0.84rem', color: 'var(--text-muted)', lineHeight: '1.65', marginBottom: '1rem' }}>
                <li><strong>Customer Name:</strong> {(!statusInfoModal.customer_name || !isNaN(statusInfoModal.customer_name)) ? `Enterprise Client (${statusInfoModal.sales_order_id})` : statusInfoModal.customer_name}</li>
                <li><strong>Product:</strong> {statusInfoModal.product_name} ({statusInfoModal.order_quantity?.toLocaleString()} units)</li>
                {getStatusExplanation(statusInfoModal.status).details.map((detail, idx) => (
                  <li key={idx}>{detail}</li>
                ))}
              </ul>
            </div>

            <div style={{ textAlign: 'right' }}>
              <button
                className="btn-sky"
                style={{ padding: '0.55rem 1.25rem' }}
                onClick={() => setStatusInfoModal(null)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* General Status Legend Modal (when clicking (i) next to Order Status table header) */}
      {showLegendModal && (
        <div className="modal-backdrop" onClick={() => setShowLegendModal(false)}>
          <div
            className="rent-card"
            style={{ maxWidth: '560px', width: '90%', margin: 'auto', zIndex: 1100 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', borderBottom: '1px solid var(--border-light)', paddingBottom: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <span style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: '24px', height: '24px', borderRadius: '50%', background: 'var(--black-primary)', color: 'white', fontSize: '0.75rem', fontWeight: 800 }}>i</span>
                <h3 style={{ fontSize: '1.15rem', fontWeight: 900, color: 'var(--black-primary)' }}>
                  Sales Order Status Definitions
                </h3>
              </div>
              <button
                type="button"
                style={{ background: 'none', border: 'none', fontSize: '1.4rem', cursor: 'pointer', fontWeight: 700 }}
                onClick={() => setShowLegendModal(false)}
              >
                &times;
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', marginBottom: '1.25rem' }}>
              <div style={{ background: '#FFFBEB', padding: '0.85rem 1rem', borderRadius: '10px', border: '1px solid #FDE68A' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
                  <span className="tag-badge tag-warning">Pending Supplier</span>
                  <strong style={{ fontSize: '0.88rem', color: 'var(--black-primary)' }}>Awaiting Raw Materials</strong>
                </div>
                <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                  Purchase Orders issued to raw material vendors. Order is waiting for supplier confirmation and warehouse material delivery.
                </div>
              </div>

              <div style={{ background: '#F0FDF4', padding: '0.85rem 1rem', borderRadius: '10px', border: '1px solid #86EFAC' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
                  <span className="tag-badge tag-success">In Production</span>
                  <strong style={{ fontSize: '0.88rem', color: '#065F46' }}>Assembly Line Active</strong>
                </div>
                <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                  All Bill of Materials (BOM) items are 100% allocated in warehouse stock. Assembly manufacturing is actively in progress.
                </div>
              </div>

              <div style={{ background: '#F0FDF4', padding: '0.85rem 1rem', borderRadius: '10px', border: '1px solid #86EFAC' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
                  <span className="tag-badge tag-success">Completed</span>
                  <strong style={{ fontSize: '0.88rem', color: '#065F46' }}>Delivered to Customer</strong>
                </div>
                <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                  Factory manufacturing, quality control tests, and shipping are finished. Order closed.
                </div>
              </div>
            </div>

            <div style={{ textAlign: 'right' }}>
              <button
                className="btn-sky"
                style={{ padding: '0.55rem 1.25rem' }}
                onClick={() => setShowLegendModal(false)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default OrdersPage;
