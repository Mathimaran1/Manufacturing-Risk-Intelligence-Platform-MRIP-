import React, { useEffect, useState } from 'react';
import Navbar, { Sidebar, TopHeader } from './components/Navbar';
import LandingPage from './components/LandingPage';
import Dashboard from './pages/Dashboard';
import OrdersPage from './pages/OrdersPage';
import ProcurementPage from './pages/ProcurementPage';
import RiskPage from './pages/RiskPage';
import SuppliersPage from './pages/SuppliersPage';
import InventoryPage from './pages/InventoryPage';
import AuditLogPage from './pages/AuditLogPage';
import SupplierDashboard from './pages/SupplierDashboard';
import SalesOrderModal from './components/SalesOrderModal';
import LoginModal from './components/LoginModal';
import AiAdvisorWidget from './components/AiAdvisorWidget';
import { getProducts } from './services/mripService';

function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [activeSOId, setActiveSOId] = useState('');
  const [isOrderModalOpen, setIsOrderModalOpen] = useState(false);
  const [isLoginModalOpen, setIsLoginModalOpen] = useState(false);
  const [sessionExpired, setSessionExpired] = useState(false);
  const [products, setProducts] = useState([]);

  // Start logged out on page reload to show Landing Page
  const [user, setUser] = useState(null);

  useEffect(() => {
    localStorage.removeItem('mrip_user');
    localStorage.removeItem('mrip_token');
  }, []);

  // A JWT can expire while the tab stays open (60 min lifetime). Without
  // this, the UI keeps looking logged in while every API call silently
  // 401s. Force a clear re-login instead of a confusing half-broken state.
  useEffect(() => {
    const handleSessionExpired = () => {
      setUser(null);
      setSessionExpired(true);
      setIsLoginModalOpen(true);
    };
    window.addEventListener('mrip-session-expired', handleSessionExpired);
    return () => window.removeEventListener('mrip-session-expired', handleSessionExpired);
  }, []);

  // /products/search requires auth, and the token is cleared on every mount
  // (line 28) so there's no token yet the instant this component first
  // renders — fetching here with a [] dependency array meant this call
  // always fired before login, always 401'd, and (since it never re-ran)
  // left the product catalog permanently empty for the whole session even
  // after logging in. Refetch whenever `user` actually becomes set instead.
  useEffect(() => {
    if (!user) return;
    getProducts()
      .then((data) => {
        setProducts(Array.isArray(data) ? data : []);
      })
      .catch(() => setProducts([]));
  }, [user]);

  const handleLoginSuccess = (userData) => {
    setUser(userData);
    localStorage.setItem('mrip_user', JSON.stringify(userData));
    if (userData?.role === 'Supplier Representative' || userData?.username?.toLowerCase().includes('supplier')) {
      setActiveTab('supplier_overview');
    } else {
      setActiveTab('dashboard');
    }
  };

  const handleLogout = () => {
    setUser(null);
    localStorage.removeItem('mrip_user');
    localStorage.removeItem('mrip_token');
    setActiveTab('dashboard');
  };

  const handleOrderCreated = () => {
    setActiveTab('orders');
  };

  return (
    <div className={`app-container ${user ? 'app-with-sidebar' : ''}`}>
      {user && (
        <Sidebar
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          user={user}
        />
      )}

      <div className="main-content">
        {user ? (
          <TopHeader
            activeTab={activeTab}
            setActiveTab={setActiveTab}
            user={user}
            onLogout={handleLogout}
            onOpenOrderModal={() => setIsOrderModalOpen(true)}
          />
        ) : (
          <Navbar onOpenLogin={() => setIsLoginModalOpen(true)} />
        )}

        <main style={{ padding: user ? '1.25rem 2rem' : undefined }}>
          {!user ? (
            <LandingPage onOpenLogin={() => setIsLoginModalOpen(true)} />
          ) : (
            <>
              {activeTab === 'dashboard' && (
                <Dashboard setActiveSOId={setActiveSOId} activeSOId={activeSOId} />
              )}
              {activeTab === 'orders' && (
                <OrdersPage
                  onOpenOrderModal={() => setIsOrderModalOpen(true)}
                  setActiveSOId={setActiveSOId}
                  activeSOId={activeSOId}
                />
              )}
              {activeTab === 'procurement' && (
                <ProcurementPage activeSOId={activeSOId} mode="registry_only" />
              )}
              {activeTab === 'counter_proposals' && (
                <ProcurementPage activeSOId={activeSOId} mode="counter_only" />
              )}
              {activeTab === 'inventory' && (
                <InventoryPage />
              )}
              {activeTab === 'risk' && (
                <RiskPage activeSOId={activeSOId} />
              )}
              {activeTab === 'suppliers' && (
                <SuppliersPage />
              )}
              {activeTab === 'audit' && (
                <AuditLogPage />
              )}
              {(activeTab === 'supplier_portal' || activeTab.startsWith('supplier_')) && (
                <SupplierDashboard
                  user={user}
                  activeSubTab={activeTab.replace('supplier_', '')}
                  setActiveSubTab={(tab) => setActiveTab(`supplier_${tab}`)}
                />
              )}
            </>
          )}
        </main>

        {isOrderModalOpen && (
          <SalesOrderModal
            isOpen={isOrderModalOpen}
            onClose={() => setIsOrderModalOpen(false)}
            onOrderCreated={handleOrderCreated}
            products={products}
          />
        )}

        {isLoginModalOpen && (
          <LoginModal
            isOpen={isLoginModalOpen}
            onClose={() => { setIsLoginModalOpen(false); setSessionExpired(false); }}
            onLoginSuccess={(userData) => { handleLoginSuccess(userData); setSessionExpired(false); }}
            sessionExpired={sessionExpired}
          />
        )}

        {/* Floating AI Operations Advisor Widget (Only for Admin/Internal Users, hidden in Supplier Portal) */}
        {user && !user.username?.toLowerCase().includes('supplier') && user.role !== 'Supplier Representative' && !activeTab.startsWith('supplier_') && (
          <AiAdvisorWidget />
        )}
      </div>
    </div>
  );
}

export default App;
