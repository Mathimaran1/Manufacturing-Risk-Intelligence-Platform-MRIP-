import React, { useState, useEffect } from 'react';
import api from '../services/api';
import { getSupplierDirectory, getQuickLoginSuppliers } from '../services/supplierAuthService';

const LoginModal = ({ isOpen = true, onClose, onLoginSuccess, sessionExpired = false }) => {
  const [username, setUsername] = useState('admin@mrip.com');
  const [password, setPassword] = useState('admin123');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [quickSuppliers, setQuickSuppliers] = useState([]);

  useEffect(() => {
    getQuickLoginSuppliers().then(list => {
      setQuickSuppliers(Array.isArray(list) ? list.slice(0, 3) : []);
    });
  }, []);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setErrorMsg('');

    try {
      // Both admin and supplier accounts are real rows in the backend `users`
      // table now (role="admin" | "supplier") — every login goes through the
      // same POST /auth/login + GET /auth/me flow, no client-side identity
      // resolution or fake tokens.
      const response = await api.post('/auth/login', { username, password });
      const token = response.data.access_token;
      localStorage.setItem('mrip_token', token);

      const me = await api.get('/auth/me');
      const isSupplier = me.data.role === 'supplier';

      let supplierExtras = {};
      if (isSupplier) {
        const suppliers = await getSupplierDirectory();
        const supplierRecord = Array.isArray(suppliers)
          ? suppliers.find(s => s.supplier_id === me.data.supplier_id)
          : null;
        supplierExtras = {
          supplier_id: me.data.supplier_id,
          supplier_name: supplierRecord?.supplier_name || me.data.full_name,
          trust_score: supplierRecord?.trust_score ?? null
        };
      }

      const user = {
        username: me.data.username,
        email: me.data.email,
        role: isSupplier ? 'Supplier Representative' : me.data.role,
        ...supplierExtras
      };
      localStorage.setItem('mrip_user', JSON.stringify(user));
      onLoginSuccess(user);
      onClose();
    } catch (err) {
      localStorage.removeItem('mrip_user');
      localStorage.removeItem('mrip_token');
      setErrorMsg(err?.response?.data?.detail || 'Invalid username or password.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span style={{ fontSize: '1.5rem', color: 'var(--sky-blue)' }}>❖</span>
            <h2 style={{ fontSize: '1.5rem', fontWeight: 900, color: 'var(--black-primary)' }}>
              Log In to MRIP Platform
            </h2>
          </div>
          <button
            onClick={onClose}
            style={{ background: 'none', border: 'none', fontSize: '1.25rem', cursor: 'pointer', color: 'var(--text-muted)' }}
          >
            ✕
          </button>
        </div>

        {sessionExpired && !errorMsg && (
          <div style={{ background: '#FEF3C7', color: '#92400E', padding: '0.75rem', borderRadius: '8px', marginBottom: '1rem', fontSize: '0.88rem', fontWeight: 600 }}>
            Your session expired. Please log in again to continue.
          </div>
        )}

        {errorMsg && (
          <div style={{ background: '#FEE2E2', color: '#991B1B', padding: '0.75rem', borderRadius: '8px', marginBottom: '1rem', fontSize: '0.88rem' }}>
            {errorMsg}
          </div>
        )}

        {/* Quick Demo Login Credentials Bar */}
        <div style={{ background: '#F0F9FF', border: '1px solid #BAE6FD', borderRadius: '8px', padding: '0.75rem 0.9rem', marginBottom: '1.25rem' }}>
          <div style={{ fontSize: '0.78rem', fontWeight: 800, color: '#0369A1', marginBottom: '0.45rem' }}>
            Login Credentials (Admin & Suppliers):
          </div>
          <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
            <button
              type="button"
              onClick={() => { setUsername('admin@mrip.com'); setPassword('admin123'); }}
              style={{ background: '#FFFFFF', border: '1px solid #CBD5E1', color: '#0F172A', padding: '0.3rem 0.65rem', borderRadius: '6px', fontSize: '0.76rem', fontWeight: 800, cursor: 'pointer' }}
            >
              Admin (admin@mrip.com / admin123)
            </button>
            {quickSuppliers.map(s => (
              <button
                key={s.supplier_id}
                type="button"
                onClick={() => { setUsername(s.supplier_id); setPassword('supplier123'); }}
                style={{ background: '#FFFFFF', border: '1px solid #7DD3FC', color: '#0369A1', padding: '0.3rem 0.65rem', borderRadius: '6px', fontSize: '0.76rem', fontWeight: 800, cursor: 'pointer' }}
              >
                {s.supplier_id} ({s.supplier_name})
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label">Username or Email</label>
            <input
              type="text"
              className="form-input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="e.g. admin, supplier, or manager"
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label">Password</label>
            <input
              type="password"
              className="form-input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              required
            />
          </div>

          <div style={{ marginTop: '1.75rem' }}>
            <button type="submit" className="btn-sky" style={{ width: '100%', padding: '0.85rem' }} disabled={loading}>
              {loading ? 'Authenticating...' : 'Log In & Continue'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default LoginModal;
