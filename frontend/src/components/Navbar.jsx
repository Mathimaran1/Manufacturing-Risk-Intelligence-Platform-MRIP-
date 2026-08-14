import React, { useEffect, useState } from 'react';
import { getPurchaseOrders, getInventory } from '../services/mripService';

// Icon Helper Function for Sidebar items using Google Material Symbols
const renderNavIcon = (id) => {
  switch (id) {
    case 'dashboard':
    case 'supplier_overview':
      return <span className="material-symbols-outlined" style={{ fontSize: '20px' }}>grid_view</span>;
    case 'orders':
      return <span className="material-symbols-outlined" style={{ fontSize: '20px' }}>shopping_bag</span>;
    case 'procurement':
    case 'supplier_orders':
      return <span className="material-symbols-outlined" style={{ fontSize: '20px' }}>description</span>;
    case 'counter_proposals':
      return <span className="material-symbols-outlined" style={{ fontSize: '20px' }}>published_with_changes</span>;
    case 'inventory':
      return <span className="material-symbols-outlined" style={{ fontSize: '20px' }}>inventory_2</span>;
    case 'risk':
      return <span className="material-symbols-outlined" style={{ fontSize: '20px' }}>trending_up</span>;
    case 'suppliers':
    case 'supplier_performance':
      return <span className="material-symbols-outlined" style={{ fontSize: '20px' }}>group</span>;
    case 'audit':
    case 'supplier_history':
      return <span className="material-symbols-outlined" style={{ fontSize: '20px' }}>history</span>;
    default:
      return <span className="material-symbols-outlined" style={{ fontSize: '20px' }}>grid_view</span>;
  }
};

// Page Title Helper Function for Top Header Bar
const getPageTitle = (tab) => {
  switch (tab) {
    case 'dashboard': return 'Dashboard Overview';
    case 'orders': return 'Sales Orders';
    case 'procurement': return 'Purchase Orders';
    case 'counter_proposals': return 'Supplier Counter Proposals';
    case 'inventory': return 'Inventory & Stock';
    case 'risk': return 'ML Risk & Finance';
    case 'suppliers': return 'Supplier Registry';
    case 'audit': return 'Audit Logs';
    case 'supplier_overview': return 'Supplier Dashboard';
    case 'supplier_orders': return 'Purchase Orders';
    case 'supplier_performance': return 'Performance Metrics';
    case 'supplier_history': return 'Contract History';
    default: return 'Manufacturing Intelligence';
  }
};

// 1. LEFT-SIDE VERTICAL NAVIGATION SIDEBAR
export const Sidebar = ({ activeTab, setActiveTab, user }) => {
  const isSupplier = user?.role === 'Supplier Representative' || (activeTab && activeTab.startsWith('supplier_'));

  const adminNavItems = [
    { id: 'dashboard', label: 'Dashboard' },
    { id: 'orders', label: 'Sales Orders' },
    { id: 'procurement', label: 'Purchase Orders' },
    { id: 'counter_proposals', label: 'Counter Proposals' },
    { id: 'inventory', label: 'Inventory' },
    { id: 'risk', label: 'ML Risk & Finance' },
    { id: 'suppliers', label: 'Suppliers' },
    { id: 'audit', label: 'Audit Logs' }
  ];

  const supplierNavItems = [
    { id: 'supplier_overview', label: 'Dashboard' },
    { id: 'supplier_orders', label: 'Purchase Orders' },
    { id: 'supplier_performance', label: 'Performance' },
    { id: 'supplier_history', label: 'History' }
  ];

  const activeNavItems = isSupplier ? supplierNavItems : adminNavItems;

  return (
    <aside className="sidebar">
      <div>
        {/* Brand Logo Header */}
        <div className="brand-logo" onClick={() => setActiveTab && setActiveTab(isSupplier ? 'supplier_overview' : 'dashboard')} style={{ cursor: 'pointer' }}>
          <div className="brand-hex-icon">M</div>
          <div>
            <div style={{ fontSize: '1.1rem', fontWeight: 900, letterSpacing: '-0.02em', color: 'var(--black-primary)', lineHeight: 1 }}>MRIP</div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', fontWeight: 600, letterSpacing: '0.01em', marginTop: '2px' }}>
              Manufacturing Intelligence
            </div>
          </div>
        </div>

        {/* Vertical Navigation Menu Links */}
        <nav className="nav-menu">
          {activeNavItems.map((item) => (
            <button
              key={item.id}
              className={`nav-link ${activeTab === item.id ? 'active' : ''}`}
              onClick={() => setActiveTab(item.id)}
            >
              {renderNavIcon(item.id)}
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
      </div>

      {/* Sidebar Footer Info */}
      <div style={{ paddingTop: '1rem', borderTop: '1px solid #F1F5F9', fontSize: '0.74rem', color: '#94A3B8', textAlign: 'center', fontWeight: 600 }}>
        MRIP Enterprise v2.4
      </div>
    </aside>
  );
};

// 2. TOP HEADER NAVBAR (Contains Page Title, Info Icon, Action Button, Notifications Bell, Profile Avatar)
export const TopHeader = ({ activeTab, setActiveTab, user, onLogout, onOpenOrderModal }) => {
  const [showNotifications, setShowNotifications] = useState(false);
  const [showProfile, setShowProfile] = useState(false);
  const [showHelpModal, setShowHelpModal] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [dismissedIds, setDismissedIds] = useState(new Set());

  // Supplier identity comes from the real lookup already resolved at login time (LoginModal),
  // not re-fetched or fabricated here.
  const isSupplierUser = user?.role === 'Supplier Representative' || (activeTab && activeTab.startsWith('supplier_'));

  const profileVendorName = user?.supplier_name || user?.username || 'Supplier';
  const profileVendorId = user?.supplier_id || (user?.username?.toUpperCase().startsWith('SUP') ? user.username.toUpperCase() : 'Unknown');
  const profileEmail = user?.email || 'Not on file';
  const activeSupplierName = profileVendorName;

  // Calculate notifications
  useEffect(() => {
    Promise.all([
      getPurchaseOrders().catch(() => []),
      getInventory().catch(() => [])
    ]).then(([pos, inv]) => {
      const liveNotes = [];

      if (Array.isArray(pos) && pos.length > 0) {
        if (isSupplierUser) {
          const myPOs = pos.filter(p => {
            const pSup = (p.supplier_name || '').toLowerCase();
            const targetSup = activeSupplierName.toLowerCase();
            return pSup && targetSup && (pSup.includes(targetSup) || targetSup.includes(pSup));
          });

          const pendingPOs = myPOs.filter(p => p.status === 'Pending');
          pendingPOs.slice(0, 3).forEach((p) => {
            liveNotes.push({
              id: `po-pending-${p.purchase_order_id}`,
              title: `New PO Assigned (${p.purchase_order_id})`,
              message: `Procurement Admin issued Purchase Order ${p.purchase_order_id} for ${p.sales_order_id || 'SO'}. Awaiting your confirmation.`,
              time: p.order_date,
              targetTab: 'supplier_orders',
              targetLabel: 'Review PO →'
            });
          });

          const counterPOs = myPOs.filter(p => p.status === 'Counter Proposal' || p.status === 'Counter Proposed');
          counterPOs.slice(0, 2).forEach((p) => {
            liveNotes.push({
              id: `po-counter-${p.purchase_order_id}`,
              title: `Counter Proposal Submitted (${p.purchase_order_id})`,
              message: `Your counter proposal for ${p.purchase_order_id} is under review by Procurement Admin.`,
              time: p.order_date,
              targetTab: 'supplier_orders',
              targetLabel: 'View Terms →'
            });
          });

          const acceptedPOs = myPOs.filter(p => p.status === 'Accepted');
          acceptedPOs.slice(0, 2).forEach((p) => {
            liveNotes.push({
              id: `po-accept-${p.purchase_order_id}`,
              title: `PO Confirmed (${p.purchase_order_id})`,
              message: `Purchase Order ${p.purchase_order_id} terms confirmed. Delivery schedule active.`,
              time: p.expected_delivery_date,
              targetTab: 'supplier_orders',
              targetLabel: 'View Contract →'
            });
          });
        } else {
          const counterPOs = pos.filter(p => p.status === 'Counter Proposal' || p.status === 'Counter Proposed');
          counterPOs.slice(0, 3).forEach((p) => {
            liveNotes.push({
              id: `po-counter-${p.purchase_order_id}`,
              title: `Supplier Counter Proposal (${p.purchase_order_id})`,
              message: `${p.supplier_name || 'Vendor'} submitted counter terms: "${p.counter_proposal_notes || 'Requested revised delivery schedule'}"`,
              time: p.order_date,
              targetTab: 'procurement',
              targetLabel: 'View Purchase Order →'
            });
          });

          const acceptedPOs = pos.filter(p => p.status === 'Accepted');
          acceptedPOs.slice(0, 2).forEach((p) => {
            liveNotes.push({
              id: `po-accept-${p.purchase_order_id}`,
              title: `PO Accepted by Supplier (${p.purchase_order_id})`,
              message: `${p.supplier_name || 'Vendor'} confirmed and accepted Purchase Order ${p.purchase_order_id}.`,
              time: p.order_date,
              targetTab: 'procurement',
              targetLabel: 'View Purchase Order →'
            });
          });

          const rejectedPOs = pos.filter(p => p.status === 'Rejected');
          rejectedPOs.slice(0, 2).forEach((p) => {
            liveNotes.push({
              id: `po-reject-${p.purchase_order_id}`,
              title: `PO Rejected (${p.purchase_order_id})`,
              message: `${p.supplier_name || 'Vendor'} rejected PO ${p.purchase_order_id}. ${p.rejection_reason || ''}`,
              time: p.order_date,
              targetTab: 'procurement',
              targetLabel: 'View Purchase Order →'
            });
          });

          // Low/Critical stock — uses the backend's own real inventory_status, not a client-side guess
          const lowStockItems = (Array.isArray(inv) ? inv : []).filter(i =>
            i.inventory_status === 'Critical Stock' || i.inventory_status === 'Low Stock'
          );

          lowStockItems.slice(0, 4).forEach((i) => {
            liveNotes.push({
              id: `inv-low-${i.material_id}`,
              title: `${i.inventory_status} (${i.material_name})`,
              message: `Warehouse stock for ${i.material_name} is at ${i.available_stock} units available (${i.inventory_status}). Purchase order recommended.`,
              time: null,
              targetTab: 'inventory',
              targetLabel: 'View Inventory →'
            });
          });
        }
      }

      if (liveNotes.length === 0) {
        liveNotes.push({
          id: 'sys-default',
          title: isSupplierUser ? 'Supplier Account Status' : 'System Operational Alert',
          message: isSupplierUser ? 'All active contracts and purchase order delivery schedules are up to date.' : 'All supplier purchase orders and warehouse stock allocations are on schedule.',
          time: 'Just now',
          targetTab: isSupplierUser ? 'supplier_orders' : 'risk',
          targetLabel: isSupplierUser ? 'View Contracts →' : 'View ML Risk →'
        });
      }

      setNotifications(liveNotes);
    });
  }, [activeTab, user]);

  useEffect(() => {
    const handleNewCustomNote = (event) => {
      const { title, message, targetTab, targetLabel } = event.detail || {};
      if (title && message) {
        const newNote = {
          id: `custom-note-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          title,
          message,
          time: 'Just now',
          targetTab: targetTab || 'procurement',
          targetLabel: targetLabel || 'View Details →'
        };
        setNotifications((prev) => [newNote, ...prev]);
      }
    };

    window.addEventListener('mrip-system-notification', handleNewCustomNote);
    return () => window.removeEventListener('mrip-system-notification', handleNewCustomNote);
  }, []);

  const activeUnreadNotes = notifications.filter(n => !dismissedIds.has(n.id));
  const unreadCount = activeUnreadNotes.length;

  const toggleNotifications = () => {
    setShowNotifications(!showNotifications);
  };

  const markAllAsSeen = () => {
    setDismissedIds(new Set(notifications.map(n => n.id)));
  };

  const handleNotificationClick = (n) => {
    setDismissedIds(prev => new Set([...prev, n.id]));
    setShowNotifications(false);
    if (n.targetTab && setActiveTab) {
      setActiveTab(n.targetTab);
    }
  };

  const dismissSingle = (e, id) => {
    e.stopPropagation();
    setDismissedIds(prev => new Set([...prev, id]));
  };

  return (
    <header className="top-navbar">
      {/* Active Page Title & Info Icon */}
      <div className="top-navbar-title">
        <h2 style={{ fontSize: '22px', fontWeight: 600, color: '#0F172A', letterSpacing: '-0.02em', display: 'flex', alignItems: 'center', gap: '0.45rem', margin: 0 }}>
          <span>{getPageTitle(activeTab)}</span>
          {(activeTab === 'procurement' || activeTab === 'supplier_orders' || activeTab === 'counter_proposals' || activeTab === 'orders' || activeTab === 'suppliers' || activeTab === 'inventory' || activeTab === 'risk') && (
            <button
              type="button"
              onClick={() => {
                if (activeTab === 'suppliers') return window.dispatchEvent(new CustomEvent('mrip-open-suppliers-info'));
                if (activeTab === 'inventory') return window.dispatchEvent(new CustomEvent('mrip-open-inventory-info'));
                if (activeTab === 'risk') return window.dispatchEvent(new CustomEvent('mrip-open-risk-info'));
                if (activeTab === 'supplier_orders' && isSupplierUser) return window.dispatchEvent(new CustomEvent('mrip-open-supplier-po-info'));
                setShowHelpModal(true);
              }}
              title="Click for Status Definitions & System Help"
              style={{
                background: 'none',
                border: 'none',
                cursor: 'pointer',
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                padding: 0,
                color: '#0F172A',
                transition: 'transform 0.15s ease'
              }}
              onMouseEnter={(e) => e.currentTarget.style.transform = 'scale(1.15)'}
              onMouseLeave={(e) => e.currentTarget.style.transform = 'scale(1)'}
            >
              <span className="material-symbols-outlined" style={{ fontSize: '22px', color: '#0F172A' }}>info</span>
            </button>
          )}
        </h2>
      </div>

      {/* Top Navbar Actions (Page Action Button + Notifications Bell + Profile Avatar) */}
      <div className="top-navbar-actions">

        {/* Primary Action Button for Sales Orders Page */}
        {activeTab === 'orders' && (
          <button
            type="button"
            onClick={onOpenOrderModal}
            style={{
              background: 'var(--sky-blue)',
              color: 'var(--black-primary)',
              border: 'none',
              padding: '0.45rem 0.95rem',
              borderRadius: '8px',
              fontWeight: 800,
              fontSize: '0.82rem',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              boxShadow: 'var(--shadow-button)'
            }}
          >
            <span className="material-symbols-outlined" style={{ fontSize: '18px' }}>add</span> Create
          </button>
        )}
        
        {/* Primary Action Button for Procurement Page */}
        {(activeTab === 'procurement' || activeTab === 'supplier_orders') && (
          <button
            type="button"
            onClick={() => window.dispatchEvent(new CustomEvent('mrip-open-po-modal'))}
            style={{
              background: 'var(--sky-blue)',
              color: 'var(--black-primary)',
              border: 'none',
              padding: '0.45rem 0.95rem',
              borderRadius: '8px',
              fontWeight: 800,
              fontSize: '0.82rem',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              boxShadow: 'var(--shadow-button)'
            }}
          >
            <span className="material-symbols-outlined" style={{ fontSize: '18px' }}>add</span> Create
          </button>
        )}

        {/* Primary Action Button for Audit Logs Page */}
        {activeTab === 'audit' && (
          <button
            type="button"
            onClick={() => window.dispatchEvent(new CustomEvent('mrip-export-audit-csv'))}
            style={{
              background: 'var(--sky-blue)',
              color: 'var(--black-primary)',
              border: 'none',
              padding: '0.45rem 0.95rem',
              borderRadius: '8px',
              fontWeight: 800,
              fontSize: '0.82rem',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              boxShadow: 'var(--shadow-button)'
            }}
          >
            <span className="material-symbols-outlined" style={{ fontSize: '18px' }}>download</span> Export Audit CSV
          </button>
        )}

        {/* Dynamic Notification Bell Button (Icon Only) */}
        <div style={{ position: 'relative' }}>
          <button
            type="button"
            onClick={toggleNotifications}
            title="System Notifications"
            style={{
              background: 'var(--bg-card-muted)',
              border: '1px solid var(--border-light)',
              borderRadius: '50%',
              width: '38px',
              height: '38px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              cursor: 'pointer',
              padding: 0,
              position: 'relative'
            }}
          >
            <span className="material-symbols-outlined" style={{ fontSize: '20px', color: '#1E293B' }}>notifications</span>
            {unreadCount > 0 && (
              <span style={{ position: 'absolute', top: '-2px', right: '-2px', background: '#DC2626', color: 'white', fontSize: '0.68rem', fontWeight: 900, width: '18px', height: '18px', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', border: '2px solid white' }}>
                {unreadCount}
              </span>
            )}
          </button>

          {/* Notification Popover Drawer */}
          {showNotifications && (
            <div
              className="rent-card"
              style={{
                position: 'absolute',
                top: 'calc(100% + 0.6rem)',
                right: 0,
                width: '340px',
                zIndex: 1100,
                boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.15)',
                border: '1px solid var(--border-light)',
                background: 'white',
                padding: '0.9rem 1rem',
                borderRadius: '12px'
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.65rem', borderBottom: '1px solid var(--border-light)', paddingBottom: '0.55rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                  <strong style={{ fontSize: '0.92rem', color: 'var(--black-primary)', fontWeight: 800 }}>
                    System Alerts
                  </strong>
                  {unreadCount > 0 ? (
                    <span style={{ fontSize: '0.72rem', background: '#FEF2F2', color: '#DC2626', fontWeight: 800, padding: '0.1rem 0.4rem', borderRadius: '9999px', border: '1px solid #FCA5A5' }}>
                      {unreadCount} new
                    </span>
                  ) : (
                    <span style={{ fontSize: '0.72rem', background: '#F0FDF4', color: '#166534', fontWeight: 800, padding: '0.1rem 0.4rem', borderRadius: '9999px', border: '1px solid #86EFAC' }}>
                      Clear ✓
                    </span>
                  )}
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                  {unreadCount > 0 && (
                    <button
                      type="button"
                      onClick={markAllAsSeen}
                      style={{ background: 'none', border: 'none', color: '#0284C7', fontSize: '0.75rem', fontWeight: 700, cursor: 'pointer', textDecoration: 'underline' }}
                    >
                      Clear All
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => setShowNotifications(false)}
                    style={{ background: '#F1F5F9', border: 'none', borderRadius: '50%', width: '22px', height: '22px', display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', color: '#64748B', fontSize: '1rem', fontWeight: 800, lineHeight: 1 }}
                  >
                    &times;
                  </button>
                </div>
              </div>

              <div style={{ maxHeight: '320px', overflowY: 'auto' }}>
                {notifications.length > 0 ? (
                  notifications.map((n) => (
                    <div
                      key={n.id}
                      onClick={() => handleNotificationClick(n)}
                      style={{
                        padding: '0.65rem 0.75rem',
                        borderRadius: '8px',
                        marginBottom: '0.45rem',
                        background: dismissedIds.has(n.id) ? '#F8FAFC' : '#EFF6FF',
                        border: `1px solid ${dismissedIds.has(n.id) ? '#E2E8F0' : '#BFDBFE'}`,
                        cursor: 'pointer',
                        position: 'relative'
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                        <strong style={{ fontSize: '0.82rem', color: '#0F172A', fontWeight: 800 }}>{n.title}</strong>
                        <button
                          type="button"
                          onClick={(e) => dismissSingle(e, n.id)}
                          style={{ background: 'none', border: 'none', color: '#94A3B8', fontSize: '0.9rem', cursor: 'pointer', padding: 0 }}
                        >
                          &times;
                        </button>
                      </div>
                      <p style={{ fontSize: '0.76rem', color: '#475569', margin: '0.25rem 0 0.4rem 0', lineHeight: 1.3 }}>
                        {n.message}
                      </p>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span style={{ fontSize: '0.7rem', color: '#94A3B8', fontWeight: 600 }}>{n.time || ''}</span>
                        <span style={{ fontSize: '0.72rem', color: '#0284C7', fontWeight: 800 }}>{n.targetLabel || 'View →'}</span>
                      </div>
                    </div>
                  ))
                ) : (
                  <div style={{ padding: '1.5rem 1rem', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                    No unread notifications
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Dynamic Profile Button (Icon Only) */}
        <div style={{ position: 'relative' }}>
          <button
            type="button"
            onClick={() => {
              setShowProfile(!showProfile);
              setShowNotifications(false);
            }}
            title="User Profile"
            style={{
              background: showProfile ? 'var(--sky-blue-light)' : 'var(--bg-card-muted)',
              border: `1px solid ${showProfile ? 'var(--sky-blue-border)' : 'var(--border-light)'}`,
              borderRadius: '50%',
              width: '38px',
              height: '38px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              cursor: 'pointer',
              padding: 0,
              transition: 'all 0.15s ease'
            }}
          >
            <span className="material-symbols-outlined" style={{ fontSize: '22px', color: '#0F172A' }}>account_circle</span>
          </button>

          {/* Streamlined Executive Profile Card Popover */}
          {showProfile && (
            <div
              style={{
                position: 'absolute',
                top: 'calc(100% + 0.6rem)',
                right: 0,
                width: '300px',
                background: '#FFFFFF',
                borderRadius: '16px',
                boxShadow: '0 20px 40px rgba(15, 23, 42, 0.18), 0 4px 12px rgba(0,0,0,0.06)',
                border: '1px solid #E2E8F0',
                padding: '1.25rem',
                zIndex: 1100,
                textAlign: 'left'
              }}
            >
              {/* Close Button */}
              <button
                type="button"
                onClick={() => setShowProfile(false)}
                style={{
                  position: 'absolute', top: '0.75rem', right: '0.75rem',
                  background: '#F1F5F9', border: 'none', borderRadius: '50%',
                  width: '24px', height: '24px', display: 'flex', alignItems: 'center',
                  justifyContent: 'center', cursor: 'pointer', color: '#64748B', fontSize: '1rem', fontWeight: 800
                }}
                title="Close Profile"
              >
                &times;
              </button>

              {/* Header: Large Avatar + Name */}
              <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '1rem' }}>
                <div style={{ position: 'relative' }}>
                  <div
                    style={{
                      width: '60px',
                      height: '60px',
                      borderRadius: '50%',
                      background: '#DCE7EE',
                      color: '#1E293B',
                      fontSize: '1.35rem',
                      fontWeight: 800,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      letterSpacing: '-0.02em'
                    }}
                  >
                    {(isSupplierUser ? profileVendorName : (user?.username || 'Admin User'))
                      .split(' ')
                      .map(n => n[0])
                      .join('')
                      .substring(0, 2)
                      .toUpperCase() || 'A'}
                  </div>
                  <div
                    style={{
                      position: 'absolute',
                      bottom: '-1px',
                      right: '-1px',
                      background: '#FFFFFF',
                      borderRadius: '50%',
                      width: '20px',
                      height: '20px',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      boxShadow: '0 2px 4px rgba(0,0,0,0.12)'
                    }}
                  >
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#16A34A" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
                      <polyline points="20 6 9 17 4 12" />
                    </svg>
                  </div>
                </div>

                <div>
                  <h3 style={{ fontSize: '1.1rem', fontWeight: 800, color: '#0F172A', margin: 0, lineHeight: 1.2 }}>
                    {isSupplierUser ? profileVendorName : (user?.username || 'admin')}
                  </h3>
                  <p style={{ fontSize: '0.78rem', color: '#64748B', margin: '0.2rem 0 0 0', fontWeight: 600 }}>
                    {user?.role || 'Procurement Admin'}
                  </p>
                </div>
              </div>

              {/* ID & Email Info Box */}
              <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '10px', padding: '0.8rem 0.9rem', display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.82rem' }}>
                  <span style={{ color: '#64748B', fontWeight: 600 }}>User ID:</span>
                  <span style={{ fontWeight: 800, color: '#0F172A', background: '#E2E8F0', padding: '0.15rem 0.5rem', borderRadius: '6px', fontSize: '0.78rem' }}>
                    {profileVendorId}
                  </span>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.82rem' }}>
                  <span style={{ color: '#64748B', fontWeight: 600 }}>Email:</span>
                  <a href={`mailto:${profileEmail}`} style={{ color: '#4F46E5', fontWeight: 700, textDecoration: 'none', fontSize: '0.8rem' }}>
                    {profileEmail}
                  </a>
                </div>
              </div>

              {/* Sign Out Button inside Profile Card */}
              {onLogout && (
                <button
                  type="button"
                  onClick={() => {
                    setShowProfile(false);
                    onLogout();
                  }}
                  style={{
                    width: '100%',
                    background: '#FEF2F2',
                    color: '#DC2626',
                    border: '1px solid #FCA5A5',
                    padding: '0.55rem',
                    borderRadius: '8px',
                    fontSize: '0.84rem',
                    fontWeight: 800,
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: '0.4rem',
                    transition: 'background 0.15s ease',
                    marginTop: '0.85rem'
                  }}
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path>
                    <polyline points="16 17 21 12 16 7"></polyline>
                    <line x1="21" y1="12" x2="9" y2="12"></line>
                  </svg>
                  Sign Out
                </button>
              )}
            </div>
          )}
        </div>

      </div>

      {/* Status Definitions & Help Modal Card */}
      {showHelpModal && (
        <div className="modal-overlay" onClick={() => setShowHelpModal(false)}>
          <div
            className="modal-card"
            style={{
              maxWidth: '520px',
              width: '92vw',
              padding: '1.5rem 1.6rem',
              borderRadius: '16px',
              background: '#FFFFFF',
              border: '1px solid #E2E8F0',
              boxShadow: '0 25px 50px -12px rgba(15, 23, 42, 0.25)',
              textAlign: 'left'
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
                  {activeTab === 'orders' ? 'Sales Order Status Definitions' : 'Purchase Order Status Definitions'}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setShowHelpModal(false)}
                style={{ background: 'none', border: 'none', fontSize: '1.3rem', cursor: 'pointer', fontWeight: 800, color: '#64748B', lineHeight: 1 }}
              >
                &times;
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              {activeTab === 'orders' ? (
                <>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', background: '#F8FAFC', padding: '0.75rem 0.95rem', borderRadius: '10px', border: '1px solid #E2E8F0' }}>
                    <span style={{ background: '#E0F2FE', color: '#0369A1', fontWeight: 800, padding: '0.25rem 0.65rem', borderRadius: '9999px', fontSize: '0.75rem', whiteSpace: 'nowrap', width: '125px', textAlign: 'center' }}>
                      Pending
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

                  <div style={{ marginTop: '0.4rem', paddingTop: '0.85rem', borderTop: '1px solid #F1F5F9' }}>
                    <div style={{ fontSize: '0.8rem', fontWeight: 900, color: '#0F172A', textTransform: 'uppercase', letterSpacing: '0.03em', marginBottom: '0.6rem' }}>
                      How the Bill of Materials financials are calculated
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                      <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '8px', padding: '0.6rem 0.8rem' }}>
                        <div style={{ fontSize: '0.8rem', fontWeight: 800, color: '#0F172A' }}>Sales Revenue</div>
                        <div style={{ fontFamily: 'Consolas, Monaco, monospace', fontSize: '0.76rem', color: '#334155', marginTop: '0.15rem' }}>
                          Order Quantity × Product Unit Price
                        </div>
                      </div>
                      <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '8px', padding: '0.6rem 0.8rem' }}>
                        <div style={{ fontSize: '0.8rem', fontWeight: 800, color: '#0F172A' }}>Req / Unit &amp; Total Order Req</div>
                        <div style={{ fontFamily: 'Consolas, Monaco, monospace', fontSize: '0.76rem', color: '#334155', marginTop: '0.15rem' }}>
                          Req / Unit = quantity of this material needed per 1 finished product (from the recipe)<br />
                          Total Order Req = Req / Unit × Order Quantity
                        </div>
                      </div>
                      <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '8px', padding: '0.6rem 0.8rem' }}>
                        <div style={{ fontSize: '0.8rem', fontWeight: 800, color: '#0F172A' }}>Unit Cost &amp; Total Cost (per material)</div>
                        <div style={{ fontFamily: 'Consolas, Monaco, monospace', fontSize: '0.76rem', color: '#334155', marginTop: '0.15rem' }}>
                          Unit Cost = live price from the cheapest qualified supplier for that quantity<br />
                          Total Cost = Total Order Req × Unit Cost
                        </div>
                      </div>
                      <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '8px', padding: '0.6rem 0.8rem' }}>
                        <div style={{ fontSize: '0.8rem', fontWeight: 800, color: '#0F172A' }}>Total Material Cost, Net Profit &amp; Margin</div>
                        <div style={{ fontFamily: 'Consolas, Monaco, monospace', fontSize: '0.76rem', color: '#334155', marginTop: '0.15rem' }}>
                          Total Material Cost = sum of every material's Total Cost<br />
                          Estimated Net Profit = Sales Revenue − Total Material Cost<br />
                          Profit Margin = (Net Profit ÷ Sales Revenue) × 100
                        </div>
                      </div>
                    </div>
                  </div>
                </>
              ) : (
                <>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', background: '#F8FAFC', padding: '0.75rem 0.95rem', borderRadius: '10px', border: '1px solid #E2E8F0' }}>
                    <span style={{ background: '#FEF3C7', color: '#B45309', fontWeight: 800, padding: '0.25rem 0.65rem', borderRadius: '9999px', fontSize: '0.75rem', whiteSpace: 'nowrap', width: '125px', textAlign: 'center' }}>
                      Counter Proposed
                    </span>
                    <span style={{ fontSize: '0.82rem', color: '#475569', fontWeight: 600, lineHeight: 1.4 }}>
                      Supplier has submitted revised terms (delivery date/price) under admin review.
                    </span>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', background: '#F8FAFC', padding: '0.75rem 0.95rem', borderRadius: '10px', border: '1px solid #E2E8F0' }}>
                    <span style={{ background: '#E0F2FE', color: '#0369A1', fontWeight: 800, padding: '0.25rem 0.65rem', borderRadius: '9999px', fontSize: '0.75rem', whiteSpace: 'nowrap', width: '125px', textAlign: 'center' }}>
                      Pending
                    </span>
                    <span style={{ fontSize: '0.82rem', color: '#475569', fontWeight: 600, lineHeight: 1.4 }}>
                      Issued to supplier and awaiting initial vendor acceptance.
                    </span>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', background: '#F8FAFC', padding: '0.75rem 0.95rem', borderRadius: '10px', border: '1px solid #E2E8F0' }}>
                    <span style={{ background: '#D1FAE5', color: '#065F46', fontWeight: 800, padding: '0.25rem 0.65rem', borderRadius: '9999px', fontSize: '0.75rem', whiteSpace: 'nowrap', width: '125px', textAlign: 'center' }}>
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
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </header>
  );
};

// 3. DEFAULT NAVBAR (For Landing Page or fallback layout)
const Navbar = ({ onOpenLogin }) => {
  return (
    <header className="navbar">
      <div className="brand-logo" style={{ cursor: 'pointer' }}>
        <div className="brand-hex-icon">M</div>
        <div>
          <div style={{ fontSize: '1.1rem', fontWeight: 900, letterSpacing: '-0.02em', color: 'var(--black-primary)', lineHeight: 1 }}>MRIP</div>
          <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', fontWeight: 600, letterSpacing: '0.01em' }}>
            Manufacturing Intelligence
          </div>
        </div>
      </div>

      <div className="nav-actions">
        {onOpenLogin && (
          <button
            onClick={onOpenLogin}
            style={{
              background: '#0F172A',
              color: '#FFFFFF',
              border: 'none',
              padding: '0.55rem 1.35rem',
              borderRadius: '8px',
              fontSize: '0.88rem',
              fontWeight: 800,
              cursor: 'pointer',
              boxShadow: '0 2px 6px rgba(15, 23, 42, 0.15)'
            }}
          >
            Get Started
          </button>
        )}
      </div>
    </header>
  );
};

export default Navbar;
