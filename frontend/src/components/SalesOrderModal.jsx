import React, { useState, useEffect } from 'react';
import { createSalesOrder, getSalesOrders } from '../services/mripService';

const SalesOrderModal = ({ isOpen = true, onClose, products = [], onOrderCreated }) => {
  const availableProducts = products;
  const [customerName, setCustomerName] = useState('');
  const [productId, setProductId] = useState('');
  const [quantity, setQuantity] = useState(10);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!productId && availableProducts.length > 0) {
      setProductId(availableProducts[0].product_id);
    }
  }, [availableProducts, productId]);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!productId) {
      alert('No products available to order.');
      return;
    }
    setLoading(true);
    try {
      const selectedProd = availableProducts.find(p => p.product_id === productId) || availableProducts[0];

      // Compute the next available numeric ID from all live and local sales orders
      const existingOrders = await getSalesOrders();
      let maxNum = 200;
      if (Array.isArray(existingOrders)) {
        existingOrders.forEach(o => {
          const num = parseInt((o.sales_order_id || '').replace(/\D/g, ''), 10) || 0;
          if (num > maxNum) maxNum = num;
        });
      }
      const formattedId = `SO${String(maxNum + 1).padStart(4, '0')}`;
      const custNameClean = (customerName || '').trim() || 'Enterprise Customer';

      const newOrder = {
        sales_order_id: formattedId,
        customer_name: custNameClean,
        customer_email: `${custNameClean.toLowerCase().replace(/[^a-z0-9]/g, '') || 'client'}@enterprise.com`,
        product_id: selectedProd.product_id,
        product_name: selectedProd.product_name,
        order_quantity: parseInt(quantity, 10) || 10,
        order_date: new Date().toISOString().split('T')[0],
        required_delivery_date: new Date(Date.now() + 14 * 86400000).toISOString().split('T')[0],
        status: 'Pending'
      };

      const created = await createSalesOrder(newOrder);

      // Notify the entire application to instantly update all open views
      window.dispatchEvent(new CustomEvent('mrip-sales-order-created', { detail: created || newOrder }));

      if (onOrderCreated) {
        onOrderCreated(created || newOrder);
      }
      onClose();
    } catch (err) {
      console.error('Failed to create sales order:', err);
      alert('Error creating Sales Order.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
          <div>
            <h2 style={{ fontSize: '1.6rem', fontWeight: 900, color: 'var(--black-primary)', letterSpacing: '-0.02em' }}>
              Place New Sales Order
            </h2>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
              Create a new customer order with instant inventory check.
            </p>
          </div>
          <button
            onClick={onClose}
            style={{ background: 'none', border: 'none', fontSize: '1.5rem', cursor: 'pointer', color: 'var(--text-muted)', lineHeight: 1 }}
          >
            ×
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          {/* Customer Name */}
          <div className="form-group">
            <label className="form-label">Customer Name</label>
            <input
              type="text"
              className="form-input"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
              placeholder="e.g. Enterprise Corp"
              required
            />
          </div>

          {/* Product Catalog Select */}
          <div className="form-group">
            <label className="form-label">Select Product Catalog Item ({availableProducts.length} Products)</label>
            <select
              className="form-select"
              value={productId}
              onChange={(e) => setProductId(e.target.value)}
              disabled={availableProducts.length === 0}
            >
              {availableProducts.length === 0 && (
                <option value="">No products loaded</option>
              )}
              {availableProducts.map(p => (
                <option key={p.product_id} value={p.product_id}>
                  {p.product_name} (${parseFloat(p.unit_price).toFixed(2)} / unit)
                </option>
              ))}
            </select>
          </div>

          {/* Order Quantity */}
          <div className="form-group">
            <label className="form-label">Order Quantity (Units)</label>
            <input
              type="number"
              className="form-input"
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              min="1"
              required
            />
          </div>

          {/* Modal Actions */}
          <div style={{ display: 'flex', gap: '0.85rem', justifyContent: 'flex-end', marginTop: '2rem' }}>
            <button type="button" className="btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn-sky" disabled={loading || availableProducts.length === 0}>
              {loading ? 'Creating Order...' : '+ Submit Sales Order'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default SalesOrderModal;
