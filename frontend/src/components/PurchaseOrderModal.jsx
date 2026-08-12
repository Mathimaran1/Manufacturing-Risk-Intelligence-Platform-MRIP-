import React, { useState, useEffect } from 'react';
import {
  createPurchaseOrder, createPurchaseOrderItem, getSalesOrders, getInventory, getPurchaseOrders,
  getBOMComponentsForProduct, getSupplierRecommendation, getPurchaseOrderItemsByMaterial, getMaterials
} from '../services/mripService';

// Helper: Get available warehouse inventory stock for a BOM raw material
const getInventoryStockForMaterial = (matName, matId, invList) => {
  if (!matName || !Array.isArray(invList) || invList.length === 0) return 0;
  const cleanMatName = matName.toLowerCase().replace(/[^a-z0-9]/g, '');
  const cleanMatId = (matId || '').toLowerCase().replace(/[^a-z0-9]/g, '');

  const found = invList.find(i => {
    const name = (i.material_name || i.MaterialName || i.name || '').toLowerCase().replace(/[^a-z0-9]/g, '');
    const id = (i.material_id || i.MaterialID || i.id || '').toLowerCase().replace(/[^a-z0-9]/g, '');
    return (cleanMatId && (id === cleanMatId || id.includes(cleanMatId) || cleanMatId.includes(id))) || 
           (name && (name === cleanMatName || cleanMatName.includes(name) || name.includes(cleanMatName)));
  });

  if (found) {
    const val = found.CurrentStock ?? found.current_stock ?? found.available_stock ?? found.AvailableStock ?? found.quantity;
    if (val !== undefined && val !== null) return Math.max(0, parseInt(val, 10) || 0);
  }
  return 0;
};

const PurchaseOrderModal = ({ isOpen = true, onClose, activeSOId, onPOCreated, onSuccess }) => {
  const notifyCreated = onPOCreated || onSuccess;
  const [activeTab, setActiveTab] = useState('auto');
  const [salesOrders, setSalesOrders] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [livePOs, setLivePOs] = useState([]);
  const [materials, setMaterials] = useState([]);
  const [salesOrderId, setSalesOrderId] = useState('');
  const [selectedSO, setSelectedSO] = useState(null);
  const [autoAllocations, setAutoAllocations] = useState([]);
  const [loading, setLoading] = useState(false);
  const [bomLoading, setBomLoading] = useState(false);
  const [manualRows, setManualRows] = useState([]);
  const [supplierOptionsByMaterialId, setSupplierOptionsByMaterialId] = useState({});

  // Load Sales Orders, Inventory, Live POs, and the Materials catalog from the backend
  useEffect(() => {
    const loadAllData = () => {
      Promise.all([
        getSalesOrders().catch(() => []),
        getInventory().catch(() => []),
        getPurchaseOrders().catch(() => []),
        getMaterials().catch(() => [])
      ]).then(([soList, invList, poList, matList]) => {
        const sorted = Array.isArray(soList) ? [...soList] : [];
        setSalesOrders(sorted);
        setInventory(Array.isArray(invList) ? invList : []);
        setLivePOs(poList || []);
        setMaterials(Array.isArray(matList) ? matList : []);

        if (sorted.length > 0) {
          const defaultSO = activeSOId ? (sorted.find(s => s.sales_order_id === activeSOId) || sorted[0]) : sorted[0];
          setSalesOrderId(defaultSO.sales_order_id);
        }
      });
    };

    if (isOpen) {
      loadAllData();
    }

    const handleNewOrder = (e) => {
      const newOrder = e.detail;
      if (newOrder && newOrder.sales_order_id) {
        setSalesOrders(prev => [newOrder, ...prev.filter(o => o.sales_order_id !== newOrder.sales_order_id)]);
        setSalesOrderId(newOrder.sales_order_id);
      }
    };
    window.addEventListener('mrip-sales-order-created', handleNewOrder);
    return () => window.removeEventListener('mrip-sales-order-created', handleNewOrder);
  }, [isOpen, activeSOId]);

  // Compute allocations whenever salesOrderId changes — driven entirely by the real
  // BOM catalog (GET /boms) and live supplier recommendations (POST /suppliers/recommend)
  useEffect(() => {
    if (!salesOrderId || salesOrders.length === 0) return;

    const matchedSO = salesOrders.find(
      s => s.sales_order_id?.toLowerCase() === salesOrderId.toLowerCase()
    ) || salesOrders[0];

    setSelectedSO(matchedSO);

    let cancelled = false;
    const computeAllocations = async () => {
      setBomLoading(true);
      const orderQty = parseInt(matchedSO.order_quantity, 10) || 10;
      const bomItems = matchedSO.product_id ? await getBOMComponentsForProduct(matchedSO.product_id) : [];

      const autoList = [];
      const customRows = [];
      const optionsMap = {};

      for (let idx = 0; idx < bomItems.length; idx++) {
        const bom = bomItems[idx];
        const totalRequired = (bom.quantity_required || 1) * orderQty;
        const warehouseStock = getInventoryStockForMaterial(bom.material_name, bom.material_id, inventory);
        const stockAllocated = Math.min(totalRequired, warehouseStock);
        const qtyNeeded = Math.max(0, totalRequired - stockAllocated);

        let recommendations = [];
        if (qtyNeeded > 0) {
          try {
            const rec = await getSupplierRecommendation(bom.material_id, qtyNeeded);
            recommendations = rec?.recommendations || [];
          } catch (e) {
            recommendations = [];
          }
        }
        optionsMap[bom.material_id] = recommendations;

        if (qtyNeeded === 0) {
          autoList.push({
            material_id: bom.material_id,
            material_name: bom.material_name,
            supplier: null,
            totalRequired, stockAllocated, quantity: 0,
            unit_cost: null, totalCost: 0
          });
        } else if (recommendations.length === 0) {
          autoList.push({
            material_id: bom.material_id,
            material_name: bom.material_name,
            supplier: null,
            totalRequired, stockAllocated, quantity: qtyNeeded,
            unit_cost: null, totalCost: 0,
            noSupplier: true,
            splitNote: 'No qualified supplier found for this material/quantity'
          });
        } else {
          // Determine remaining live capacity per ranked candidate from real PO + item records
          const poItemsForMaterial = await getPurchaseOrderItemsByMaterial(bom.material_id);
          const usedBySupplier = (supplierId) => poItemsForMaterial
            .filter(item => {
              const po = livePOs.find(p => p.purchase_order_id === item.purchase_order_id);
              return po && po.supplier_id === supplierId && po.status !== 'Rejected' && po.status !== 'Cancelled';
            })
            .reduce((sum, item) => sum + (parseInt(item.quantity, 10) || 0), 0);

          let remainingNeed = qtyNeeded;
          let candidateIdx = 0;
          while (remainingNeed > 0 && candidateIdx < recommendations.length) {
            const candidate = recommendations[candidateIdx];
            const used = usedBySupplier(candidate.supplier_id);
            const remainingCapacity = Math.max(0, (candidate.capacity || 0) - used);
            const allocQty = Math.min(remainingNeed, remainingCapacity);

            if (allocQty > 0) {
              autoList.push({
                material_id: bom.material_id,
                material_name: bom.material_name,
                supplier: { id: candidate.supplier_id, name: candidate.supplier_name },
                totalRequired,
                stockAllocated: candidateIdx === 0 ? stockAllocated : 0,
                quantity: allocQty,
                unit_cost: candidate.unit_price,
                totalCost: allocQty * candidate.unit_price,
                isCapacitySplit: candidateIdx > 0,
                splitNote: candidateIdx > 0 ? `Overflow — routed to ${candidate.supplier_name} (rank #${candidateIdx + 1})` : undefined
              });
              remainingNeed -= allocQty;
            }
            candidateIdx += 1;
          }

          if (remainingNeed > 0) {
            autoList.push({
              material_id: bom.material_id,
              material_name: bom.material_name,
              supplier: null,
              totalRequired, stockAllocated: 0, quantity: remainingNeed,
              unit_cost: null, totalCost: 0,
              noSupplier: true,
              splitNote: 'No remaining supplier capacity for this quantity'
            });
          }
        }

        const topRec = recommendations[0];
        customRows.push({
          id: idx + 1,
          material: bom.material_name,
          material_id: bom.material_id,
          supplier: topRec?.supplier_name || '',
          supplier_id: topRec?.supplier_id || '',
          quantity: qtyNeeded,
          unit_cost: topRec?.unit_price ?? 0,
          isStandardBOM: true
        });
      }

      if (!cancelled) {
        setAutoAllocations(autoList);
        setManualRows(customRows);
        setSupplierOptionsByMaterialId(optionsMap);
        setBomLoading(false);
      }
    };

    computeAllocations();
    return () => { cancelled = true; };
  }, [salesOrderId, salesOrders, inventory, livePOs]);

  // Lazily fetch live supplier options for materials added manually (not part of the BOM)
  useEffect(() => {
    const missingIds = [...new Set(manualRows.map(r => r.material_id).filter(id => id && !(id in supplierOptionsByMaterialId)))];
    if (missingIds.length === 0) return;
    let cancelled = false;
    (async () => {
      const updates = {};
      for (const id of missingIds) {
        const row = manualRows.find(r => r.material_id === id);
        const qty = parseInt(row?.quantity, 10) || 1;
        try {
          const rec = await getSupplierRecommendation(id, qty);
          updates[id] = rec?.recommendations || [];
        } catch (e) {
          updates[id] = [];
        }
      }
      if (!cancelled) setSupplierOptionsByMaterialId(prev => ({ ...prev, ...updates }));
    })();
    return () => { cancelled = true; };
  }, [manualRows, supplierOptionsByMaterialId]);

  if (!isOpen) return null;

  const totalAutoCost = autoAllocations.reduce((acc, a) => acc + a.totalCost, 0);
  const totalManualCost = manualRows.reduce((acc, r) => acc + ((parseInt(r.quantity, 10) || 0) * (parseFloat(r.unit_cost) || 0)), 0);

  // Compute the next PO id from the real max existing PO number (no assumed baseline)
  const getNextPOCount = async () => {
    const allExistingPOs = await getPurchaseOrders();
    let maxNum = 0;
    if (Array.isArray(allExistingPOs)) {
      allExistingPOs.forEach(p => {
        const num = parseInt((p.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;
        if (num > maxNum) maxNum = num;
      });
    }
    return maxNum;
  };

  // Bulk Issue Auto Allocation POs — creates a real PurchaseOrder header + PurchaseOrderItem line per allocation
  const handleBulkAutoIssue = async () => {
    setLoading(true);
    try {
      let currentPOCount = await getNextPOCount();
      const createdPOsList = [];
      const issuable = autoAllocations.filter(a => a.supplier && a.quantity > 0);

      for (const alloc of issuable) {
        currentPOCount += 1;
        const poId = `PO${String(currentPOCount).padStart(4, '0')}`;

        const newPO = {
          purchase_order_id: poId,
          sales_order_id: salesOrderId,
          supplier_id: alloc.supplier.id,
          supplier_name: alloc.supplier.name,
          order_date: new Date().toISOString().split('T')[0],
          expected_delivery_date: new Date(Date.now() + 14 * 86400000).toISOString().split('T')[0],
          status: 'Pending',
          counter_proposal_notes: alloc.splitNote || 'Awaiting supplier confirmation'
        };

        const created = await createPurchaseOrder(newPO);
        await createPurchaseOrderItem({
          purchase_order_item_id: `${poId}-ITM1`,
          purchase_order_id: poId,
          material_id: alloc.material_id,
          material_name: alloc.material_name,
          product_id: selectedSO?.product_id || '',
          product_name: selectedSO?.product_name || '',
          quantity: alloc.quantity,
          unit_price: alloc.unit_cost,
          total_price: alloc.totalCost
        });
        createdPOsList.push(created || newPO);
      }

      window.dispatchEvent(new CustomEvent('mrip-purchase-order-created', { detail: createdPOsList }));
      window.dispatchEvent(new CustomEvent('mrip-inventory-updated'));
      if (notifyCreated) notifyCreated(createdPOsList);

      onClose();
    } catch (err) {
      console.error('Error issuing POs:', err);
    } finally {
      setLoading(false);
    }
  };

  // Bulk Issue Custom Manual POs
  const handleBulkManualIssue = async () => {
    setLoading(true);
    try {
      let currentPOCount = await getNextPOCount();
      const createdPOsList = [];

      for (const row of manualRows) {
        if (!row.material || !row.material_id || !row.supplier_id || !row.quantity) continue;
        currentPOCount += 1;
        const poId = `PO${String(currentPOCount).padStart(4, '0')}`;
        const qty = parseInt(row.quantity, 10) || 0;
        const cost = parseFloat(row.unit_cost) || 0;

        const newPO = {
          purchase_order_id: poId,
          sales_order_id: salesOrderId,
          supplier_id: row.supplier_id,
          supplier_name: row.supplier,
          order_date: new Date().toISOString().split('T')[0],
          expected_delivery_date: new Date(Date.now() + 14 * 86400000).toISOString().split('T')[0],
          status: 'Pending',
          counter_proposal_notes: 'Awaiting supplier confirmation'
        };

        const created = await createPurchaseOrder(newPO);
        await createPurchaseOrderItem({
          purchase_order_item_id: `${poId}-ITM1`,
          purchase_order_id: poId,
          material_id: row.material_id,
          material_name: row.material,
          product_id: selectedSO?.product_id || '',
          product_name: selectedSO?.product_name || '',
          quantity: qty,
          unit_price: cost,
          total_price: qty * cost
        });
        createdPOsList.push(created || newPO);
      }

      window.dispatchEvent(new CustomEvent('mrip-purchase-order-created', { detail: createdPOsList }));
      if (notifyCreated) notifyCreated(createdPOsList);

      onClose();
    } catch (err) {
      console.error('Error issuing custom POs:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleAddManualRow = () => {
    const defaultMat = materials[0];
    if (!defaultMat) return;
    const options = supplierOptionsByMaterialId[defaultMat.material_id] || [];

    setManualRows(prev => [
      ...prev,
      {
        id: Date.now(),
        material: defaultMat.material_name,
        material_id: defaultMat.material_id,
        supplier: options[0]?.supplier_name || '',
        supplier_id: options[0]?.supplier_id || '',
        quantity: 100,
        unit_cost: options[0]?.unit_price ?? (defaultMat.unit_cost || 0),
        isStandardBOM: false
      }
    ]);
  };

  const handleUpdateManualRow = (id, field, value) => {
    setManualRows(prev => prev.map(r => {
      if (r.id !== id) return r;
      const updated = { ...r, [field]: value };
      if (field === 'material') {
        const mat = materials.find(m => m.material_name === value);
        updated.material_id = mat?.material_id || '';
        const options = supplierOptionsByMaterialId[updated.material_id] || [];
        updated.supplier = options[0]?.supplier_name || '';
        updated.supplier_id = options[0]?.supplier_id || '';
        updated.unit_cost = options[0]?.unit_price ?? (mat?.unit_cost || 0);
      }
      if (field === 'supplier') {
        const options = supplierOptionsByMaterialId[r.material_id] || [];
        const sup = options.find(s => s.supplier_name === value);
        updated.supplier_id = sup?.supplier_id || '';
        if (sup) updated.unit_cost = sup.unit_price;
      }
      return updated;
    }));
  };

  const handleRemoveManualRow = (id) => {
    setManualRows(prev => prev.filter(r => r.id !== id));
  };

  return (
    <div className="modal-overlay" style={{ padding: '0.75rem' }}>
      <div className="modal-card" style={{ maxWidth: '960px', width: '96%', maxHeight: '94vh', padding: '1rem 1.25rem', overflowY: 'auto' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
          <div>
            <h2 style={{ fontSize: '1.45rem', fontWeight: 900, color: 'var(--black-primary)', letterSpacing: '-0.02em', margin: 0 }}>
              Issue Purchase Orders
            </h2>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '0.1rem', marginBottom: 0 }}>
              Capacity is computed live from actual PO records in the database.
            </p>
          </div>
          <button
            onClick={onClose}
            style={{ background: 'none', border: 'none', fontSize: '1.4rem', cursor: 'pointer', color: 'var(--text-muted)', lineHeight: 1 }}
          >
            ×
          </button>
        </div>

        {/* Target Sales Order Selector & Procurement Mode */}
        <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: '0.85rem', marginBottom: '0.75rem', alignItems: 'center' }}>
          <div>
            <label className="form-label" style={{ fontWeight: 800, fontSize: '0.78rem', marginBottom: '0.2rem' }}>Target Sales Order</label>
            <select
              className="form-select"
              value={salesOrderId}
              onChange={(e) => setSalesOrderId(e.target.value)}
              style={{ fontWeight: 800, padding: '0.4rem 0.6rem', fontSize: '0.82rem' }}
            >
              {salesOrders.map(so => (
                <option key={so.sales_order_id} value={so.sales_order_id}>
                  {so.sales_order_id} — {so.customer_name || 'Customer'} ({so.product_name} x {so.order_quantity} units)
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="form-label" style={{ fontWeight: 800, fontSize: '0.78rem', marginBottom: '0.2rem' }}>Procurement Mode</label>
            <div style={{ display: 'flex', background: 'var(--bg-card-muted)', padding: '0.2rem', borderRadius: '8px' }}>
              <button
                type="button"
                style={{
                  flex: 1, padding: '0.35rem', borderRadius: '6px', border: 'none', fontSize: '0.78rem',
                  fontWeight: 800, cursor: 'pointer',
                  background: activeTab === 'auto' ? 'var(--sky-blue)' : 'transparent',
                  color: 'var(--black-primary)'
                }}
                onClick={() => setActiveTab('auto')}
              >
                Auto Allocation Plan
              </button>
              <button
                type="button"
                style={{
                  flex: 1, padding: '0.35rem', borderRadius: '6px', border: 'none', fontSize: '0.78rem',
                  fontWeight: 800, cursor: 'pointer',
                  background: activeTab === 'manual' ? 'var(--sky-blue)' : 'transparent',
                  color: 'var(--black-primary)'
                }}
                onClick={() => setActiveTab('manual')}
              >
                Custom PO Table ({manualRows.length})
              </button>
            </div>
          </div>
        </div>

        {/* Selected Sales Order Summary Info Box */}
        {selectedSO && (
          <div style={{ background: 'var(--sky-blue-light)', border: '1px solid var(--sky-blue-border)', borderRadius: '6px', padding: '0.45rem 0.85rem', marginBottom: '0.75rem', display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem' }}>
            <div>
              <strong>Order Details:</strong> {selectedSO.sales_order_id} | {selectedSO.customer_name}
            </div>
            <div>
              <strong>Product:</strong> {selectedSO.product_name} ({selectedSO.order_quantity} units)
            </div>
          </div>
        )}

        {/* AUTO ALLOCATION TABLE */}
        {activeTab === 'auto' ? (
          <div className="table-wrapper" style={{ maxHeight: '210px', overflowY: 'auto', marginBottom: '0.75rem' }}>
            <table className="rent-table" style={{ width: '100%', fontSize: '0.82rem' }}>
              <thead>
                <tr>
                  <th style={{ width: '28%' }}>Raw Material</th>
                  <th style={{ width: '28%' }}>Matched Supplier</th>
                  <th style={{ width: '20%' }}>Allocation Status</th>
                  <th style={{ width: '12%' }}>Quantity</th>
                  <th style={{ width: '12%' }}>Unit Cost ($)</th>
                </tr>
              </thead>
              <tbody>
                {bomLoading ? (
                  <tr>
                    <td colSpan="5" style={{ textAlign: 'center', padding: '1.5rem', color: 'var(--text-muted)' }}>
                      Loading live BOM, inventory & supplier data...
                    </td>
                  </tr>
                ) : autoAllocations.length === 0 ? (
                  <tr>
                    <td colSpan="5" style={{ textAlign: 'center', padding: '1.5rem', color: 'var(--text-muted)' }}>
                      {salesOrders.length === 0 ? 'Loading sales orders...' : 'No BOM defined for this product.'}
                    </td>
                  </tr>
                ) : (
                  autoAllocations.map((alloc, idx) => {
                    const stock = alloc.stockAllocated || 0;
                    const poNeeded = alloc.quantity;
                    const statusText = alloc.noSupplier
                      ? 'No Supplier Available'
                      : stock > 0
                      ? (poNeeded > 0 ? `Stock Allocated (${stock}/${poNeeded})` : '100% In-Stock')
                      : 'Direct Allocation';
                    const badgeClass = alloc.noSupplier ? 'tag-danger' : poNeeded === 0 ? 'tag-success' : stock > 0 ? 'tag-warning' : 'tag-success';

                    return (
                      <tr key={idx}>
                        <td style={{ fontWeight: 800, color: 'var(--black-primary)', padding: '0.4rem 0.6rem' }}>{alloc.material_name}</td>
                        <td style={{ fontWeight: 800, color: 'var(--black-primary)', padding: '0.4rem 0.6rem' }}>{alloc.supplier ? alloc.supplier.name : '—'}</td>
                        <td style={{ padding: '0.4rem 0.6rem' }}>
                          <span className={`tag-badge ${badgeClass}`} title={alloc.splitNote || ''}>
                            {statusText}
                          </span>
                        </td>
                        <td style={{ padding: '0.4rem 0.6rem' }}>{alloc.quantity.toLocaleString()} units</td>
                        <td style={{ padding: '0.4rem 0.6rem' }}>{alloc.unit_cost != null ? `$${alloc.unit_cost.toFixed(2)}` : 'N/A'}</td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        ) : (
          /* COMPLETE MATERIAL LIST CUSTOM PO TABLE */
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
              <span style={{ fontSize: '0.82rem', fontWeight: 800, color: 'var(--black-primary)' }}>
                All BOM Component PO Lines for {selectedSO?.product_name || 'Product'} ({manualRows.length} Items)
              </span>
              <button
                type="button"
                className="btn-sky"
                style={{ padding: '0.25rem 0.65rem', fontSize: '0.75rem', fontWeight: 800 }}
                onClick={handleAddManualRow}
              >
                + Add Material Line
              </button>
            </div>

            <div className="table-wrapper" style={{ maxHeight: '210px', overflowY: 'auto', marginBottom: '0.75rem' }}>
              <table className="rent-table" style={{ width: '100%', fontSize: '0.82rem' }}>
                <thead>
                  <tr>
                    <th style={{ width: '28%', padding: '0.4rem 0.6rem' }}>Raw Material Name</th>
                    <th style={{ width: '34%', padding: '0.4rem 0.6rem' }}>Supplier Selection (live ranked)</th>
                    <th style={{ width: '11%', padding: '0.4rem 0.6rem' }}>Quantity</th>
                    <th style={{ width: '11%', padding: '0.4rem 0.6rem' }}>Unit Cost ($)</th>
                    <th style={{ width: '12%', padding: '0.4rem 0.6rem' }}>Line Total ($)</th>
                    <th style={{ width: '4%', padding: '0.4rem 0.6rem' }}></th>
                  </tr>
                </thead>
                <tbody>
                  {manualRows.length === 0 ? (
                    <tr>
                      <td colSpan="6" style={{ textAlign: 'center', padding: '1.5rem', color: 'var(--text-muted)' }}>
                        No PO lines added. Click '+ Add Material Line' to add a custom material purchase order item.
                      </td>
                    </tr>
                  ) : (
                    manualRows.map((row) => {
                      const qty = parseInt(row.quantity, 10) || 0;
                      const cost = parseFloat(row.unit_cost) || 0;
                      const lineTotal = qty * cost;
                      const rankedSuppliers = supplierOptionsByMaterialId[row.material_id] || [];

                      return (
                        <tr key={row.id}>
                          {/* Clean Non-Editable Material Name Label */}
                          <td style={{ fontWeight: 800, color: 'var(--black-primary)', padding: '0.4rem 0.6rem' }}>
                            {row.isStandardBOM ? (
                              <span>{row.material}</span>
                            ) : (
                              <select
                                className="form-select"
                                style={{ padding: '0.25rem 0.4rem', fontSize: '0.78rem', fontWeight: 800 }}
                                value={row.material}
                                onChange={(e) => handleUpdateManualRow(row.id, 'material', e.target.value)}
                              >
                                {materials.map(m => (
                                  <option key={m.material_id} value={m.material_name}>{m.material_name}</option>
                                ))}
                              </select>
                            )}
                          </td>

                          {/* Live Ranked Supplier Dropdown (cheapest qualified supplier first, from POST /suppliers/recommend) */}
                          <td style={{ padding: '0.4rem 0.6rem' }}>
                            <select
                              className="form-select"
                              style={{
                                padding: '0.25rem 0.4rem',
                                fontSize: '0.78rem',
                                fontWeight: 800
                              }}
                              value={row.supplier}
                              onChange={(e) => handleUpdateManualRow(row.id, 'supplier', e.target.value)}
                            >
                              {rankedSuppliers.length === 0 ? (
                                <option value="">No qualified suppliers found</option>
                              ) : rankedSuppliers.map((s, rIdx) => (
                                <option key={s.supplier_id} value={s.supplier_name}>
                                  {rIdx + 1}) {s.supplier_name} (${s.unit_price.toFixed(2)}/unit, {s.lead_time}d lead)
                                </option>
                              ))}
                            </select>
                          </td>

                          <td style={{ padding: '0.4rem 0.6rem' }}>
                            <input
                              type="number"
                              className="form-input"
                              style={{ padding: '0.25rem 0.4rem', fontSize: '0.78rem', width: '75px' }}
                              value={row.quantity}
                              min="1"
                              onChange={(e) => handleUpdateManualRow(row.id, 'quantity', e.target.value)}
                            />
                          </td>

                          <td style={{ padding: '0.4rem 0.6rem' }}>
                            <input
                              type="number"
                              className="form-input"
                              style={{ padding: '0.25rem 0.4rem', fontSize: '0.78rem', width: '70px' }}
                              value={row.unit_cost}
                              step="0.01"
                              min="0"
                              onChange={(e) => handleUpdateManualRow(row.id, 'unit_cost', e.target.value)}
                            />
                          </td>

                          <td style={{ fontWeight: 800, color: 'var(--black-primary)', padding: '0.4rem 0.6rem' }}>
                            ${lineTotal.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                          </td>

                          <td style={{ padding: '0.4rem 0.6rem' }}>
                            <button
                              type="button"
                              style={{ background: '#FEE2E2', color: '#991B1B', border: 'none', width: '22px', height: '22px', borderRadius: '50%', cursor: 'pointer', fontWeight: 800, fontSize: '0.75rem', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}
                              onClick={() => handleRemoveManualRow(row.id)}
                            >
                              ✕
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Footer Summary & Buttons */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: '0.65rem', borderTop: '1px solid var(--border-color)', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div style={{ fontSize: '1rem', fontWeight: 900, color: 'var(--black-primary)' }}>
            TOTAL PROCUREMENT AMOUNT: <span style={{ color: '#065F46' }}>
              ${(activeTab === 'auto' ? totalAutoCost : totalManualCost).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </span>
          </div>

          <div style={{ display: 'flex', gap: '0.6rem' }}>
            <button
              className="btn-dark"
              style={{ padding: '0.45rem 1.1rem', fontSize: '0.82rem' }}
              onClick={onClose}
              disabled={loading}
            >
              Cancel
            </button>

            {activeTab === 'auto' ? (
              <button
                className="btn-sky"
                style={{ padding: '0.45rem 1.25rem', fontSize: '0.82rem', fontWeight: 800 }}
                onClick={handleBulkAutoIssue}
                disabled={loading || autoAllocations.length === 0}
              >
                {loading ? 'Issuing POs...' : `Confirm & Issue All ${autoAllocations.length} POs`}
              </button>
            ) : (
              <button
                className="btn-sky"
                style={{ padding: '0.45rem 1.25rem', fontSize: '0.82rem', fontWeight: 800 }}
                onClick={handleBulkManualIssue}
                disabled={loading || manualRows.length === 0}
              >
                {loading ? 'Issuing POs...' : `Confirm & Issue ${manualRows.length} Custom POs`}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default PurchaseOrderModal;
