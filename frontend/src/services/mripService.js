import axios from 'axios';

// Base URL for all API calls — connects to the FastAPI backend
const API_BASE_URL = 'http://localhost:8000/api/v1';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Attach Authorization token from localStorage only if valid
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('mrip_token');
  if (token && token !== 'undefined' && token !== 'null') {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
}, (error) => Promise.reject(error));

// -----------------------------------------------------------------------
// Dashboard
// -----------------------------------------------------------------------
export const getDashboardSummary = async () => {
  try {
    const response = await api.get('/dashboard/summary');
    return response.data;
  } catch (error) {
    console.error('Error fetching dashboard summary:', error);
    return null;
  }
};

export const getDashboardCharts = async () => {
  try {
    const response = await api.get('/dashboard/charts');
    return response.data;
  } catch (error) {
    console.error('Error fetching dashboard charts:', error);
    return null;
  }
};

export const getExecutiveKPIs = async () => {
  try {
    const response = await api.get('/dashboard/kpis');
    return response.data;
  } catch (error) {
    console.error('Error fetching KPIs:', error);
    return null;
  }
};

// -----------------------------------------------------------------------
// Products — uses POST /search since there is no GET /products/
// -----------------------------------------------------------------------
export const getProducts = async () => {
  try {
    const response = await api.post('/products/search', { size: 200 });
    return response.data?.items || response.data || [];
  } catch (error) {
    console.error('Error fetching products:', error);
    return [];
  }
};

// -----------------------------------------------------------------------
// Sales Orders — GET /sales-orders/ returns unified array (DB + Local + Master)
// -----------------------------------------------------------------------
export const getSalesOrders = async () => {
  let backendOrders = [];
  try {
    const response = await api.get('/sales-orders/');
    backendOrders = Array.isArray(response.data) ? response.data : (response.data?.items || response.data || []);
  } catch (error) {
    backendOrders = [];
  }

  // Load custom/runtime localStorage orders
  let localOrders = [];
  try {
    const saved = localStorage.getItem('mrip_sales_orders');
    if (saved) {
      const parsed = JSON.parse(saved);
      if (Array.isArray(parsed)) localOrders = parsed;
    }
  } catch (e) {
    localOrders = [];
  }

  // Merge map: local (runtime) -> backend (authoritative)
  const map = new Map();
  localOrders.forEach(o => { if (o && o.sales_order_id) map.set(o.sales_order_id, o); });
  backendOrders.forEach(o => { if (o && o.sales_order_id) map.set(o.sales_order_id, o); });

  const merged = Array.from(map.values());
  // Sort descending by sales order numeric ID (newest / highest number first)
  merged.sort((a, b) => {
    const numA = parseInt((a.sales_order_id || '').replace(/\D/g, ''), 10) || 0;
    const numB = parseInt((b.sales_order_id || '').replace(/\D/g, ''), 10) || 0;
    return numB - numA;
  });

  return merged;
};

export const createSalesOrder = async (orderData) => {
  // Always persist into localStorage for instant UI reactivity across all components
  try {
    const saved = localStorage.getItem('mrip_sales_orders');
    let localList = saved ? JSON.parse(saved) : [];
    if (!Array.isArray(localList)) localList = [];
    localList = [orderData, ...localList.filter(o => o.sales_order_id !== orderData.sales_order_id)];
    localStorage.setItem('mrip_sales_orders', JSON.stringify(localList));
  } catch (e) {
    console.error('Error saving SO to localStorage:', e);
  }

  try {
    const response = await api.post('/sales-orders/', orderData);
    return response.data;
  } catch (error) {
    console.error('Error creating sales order in backend API:', error);
    return orderData;
  }
};

// -----------------------------------------------------------------------
// BOMs — GET /boms/ returns all BOMs
// -----------------------------------------------------------------------
export const getBOMs = async () => {
  try {
    const response = await api.get('/boms/');
    return response.data?.items || response.data || [];
  } catch (error) {
    console.error('Error fetching BOMs:', error);
    return [];
  }
};

// -----------------------------------------------------------------------
// Inventory — use POST /inventory/search
// -----------------------------------------------------------------------
export const getInventory = async () => {
  try {
    const response = await api.post('/inventory/search', { size: 200 });
    return response.data?.items || response.data || [];
  } catch (error) {
    console.error('Error fetching inventory:', error);
    return [];
  }
};

// -----------------------------------------------------------------------
// Purchase Orders — GET /purchase-orders/ returns unified list (DB + Local)
// -----------------------------------------------------------------------
export const getPurchaseOrders = async () => {
  let backendPOs = [];
  try {
    const response = await api.get('/purchase-orders/');
    backendPOs = Array.isArray(response.data) ? response.data : (response.data?.items || response.data || []);
  } catch (error) {
    backendPOs = [];
  }

  // Load custom/runtime localStorage POs
  let localPOs = [];
  try {
    const saved = localStorage.getItem('mrip_purchase_orders');
    if (saved) {
      const parsed = JSON.parse(saved);
      if (Array.isArray(parsed)) localPOs = parsed;
    }
  } catch (e) {
    localPOs = [];
  }

  const map = new Map();
  localPOs.forEach(p => { if (p && p.purchase_order_id) map.set(p.purchase_order_id, p); });
  backendPOs.forEach(p => { if (p && p.purchase_order_id) map.set(p.purchase_order_id, { ...map.get(p.purchase_order_id), ...p }); });

  const merged = Array.from(map.values());
  merged.sort((a, b) => {
    const numA = parseInt((a.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;
    const numB = parseInt((b.purchase_order_id || '').replace(/\D/g, ''), 10) || 0;
    return numB - numA;
  });

  return merged;
};

export const createPurchaseOrder = async (poData) => {
  // Always persist into localStorage for instant UI reactivity across all tabs
  try {
    const saved = localStorage.getItem('mrip_purchase_orders');
    let localList = saved ? JSON.parse(saved) : [];
    if (!Array.isArray(localList)) localList = [];
    localList = [poData, ...localList.filter(p => p.purchase_order_id !== poData.purchase_order_id)];
    localStorage.setItem('mrip_purchase_orders', JSON.stringify(localList));
  } catch (e) {
    console.error('Error saving PO to localStorage:', e);
  }

  try {
    const response = await api.post('/purchase-orders/', poData);
    return response.data;
  } catch (error) {
    console.error('Error creating purchase order in backend API:', error);
    return poData;
  }
};

// -----------------------------------------------------------------------
// Materials — use POST /materials/search
// -----------------------------------------------------------------------
export const getMaterials = async () => {
  try {
    const response = await api.post('/materials/search', { size: 200 });
    return response.data?.items || response.data || [];
  } catch (error) {
    console.error('Error fetching materials:', error);
    return [];
  }
};

// -----------------------------------------------------------------------
// Suppliers — use POST /suppliers/search
// -----------------------------------------------------------------------
export const getSuppliers = async () => {
  try {
    const response = await api.post('/suppliers/search', { size: 200 });
    return response.data?.items || response.data || [];
  } catch (error) {
    console.error('Error fetching suppliers:', error);
    return [];
  }
};

export const updateSupplier = async (supplierId, payload) => {
  const response = await api.put(`/suppliers/${supplierId}`, payload);
  return response.data;
};

// -----------------------------------------------------------------------
// Supplier <-> Material mapping — use POST /supplier-materials/search
// -----------------------------------------------------------------------
export const getSupplierMaterials = async (filters = {}) => {
  try {
    const response = await api.post('/supplier-materials/search', { size: 500, ...filters });
    return response.data?.items || response.data || [];
  } catch (error) {
    console.error('Error fetching supplier materials:', error);
    return [];
  }
};

// -----------------------------------------------------------------------
// Supplier-side PO negotiation — supplier interaction endpoints
// -----------------------------------------------------------------------
export const supplierAcceptPO = async (poId) => {
  const response = await api.post(`/supplier-interaction/orders/${poId}/accept`);
  return response.data;
};

export const supplierRejectPO = async (poId, reason = 'Supplier unable to fulfill') => {
  const response = await api.post(`/supplier-interaction/orders/${poId}/reject`, { reason });
  return response.data;
};

export const supplierCounterProposal = async (poId, { proposedQuantity, proposedDeliveryDate, proposedUnitPrice, notes } = {}) => {
  const response = await api.post(`/supplier-interaction/orders/${poId}/counter-proposal`, {
    proposed_quantity: proposedQuantity != null ? Number(proposedQuantity) : null,
    proposed_delivery_date: proposedDeliveryDate || null,
    proposed_unit_price: proposedUnitPrice != null ? Number(proposedUnitPrice) : null,
    notes: notes || null
  });
  return response.data;
};

// -----------------------------------------------------------------------
// Counter Proposal Reviews — supplier interaction endpoints
// -----------------------------------------------------------------------
export const reviewCounterProposal = async (poId, decision) => {
  const endpoint = decision === 'accept'
    ? `/supplier-interaction/orders/${poId}/admin-accept-counter`
    : `/supplier-interaction/orders/${poId}/admin-reject-counter`;
  const response = await api.post(endpoint);
  return response.data;
};

export const adminApproveCounterProposal = async (poId) => {
  return reviewCounterProposal(poId, 'accept');
};

export const adminRejectCounterProposal = async (poId) => {
  return reviewCounterProposal(poId, 'reject');
};

export const adminCounterProposal = async (poId, { proposedQuantity, proposedUnitPrice, proposedDeliveryDate, notes } = {}) => {
  const response = await api.post(`/supplier-interaction/orders/${poId}/admin-counter`, {
    proposed_quantity: proposedQuantity != null ? Number(proposedQuantity) : null,
    proposed_delivery_date: proposedDeliveryDate || null,
    proposed_unit_price: proposedUnitPrice != null ? Number(proposedUnitPrice) : null,
    notes: notes || null
  });
  return response.data;
};

// -----------------------------------------------------------------------
// Multi-Model ML Risk Prediction Engine — backend-computed only
// -----------------------------------------------------------------------
export const calculateMLRisk = async (soId) => {
  const response = await api.post(`/risks/evaluate/${soId}`, {});
  return response.data;
};

// -----------------------------------------------------------------------
// BOM — fetched from the real backend catalog (GET /boms/?product_id=)
// -----------------------------------------------------------------------
export const getBOMComponentsForProduct = async (productId) => {
  if (!productId) return [];
  const response = await api.get('/boms/', { params: { product_id: productId } });
  return response.data || [];
};

// -----------------------------------------------------------------------
// Supplier recommendation for a material — POST /suppliers/recommend
// Returns the ranked live supplier list (price, lead time, capacity)
// -----------------------------------------------------------------------
export const getSupplierRecommendation = async (materialId, quantity) => {
  const response = await api.post('/suppliers/recommend', { material_id: materialId, quantity });
  return response.data;
};

// -----------------------------------------------------------------------
// Purchase Order line items — GET /purchase-order-items/search
// -----------------------------------------------------------------------
export const getPurchaseOrderItems = async (purchaseOrderId) => {
  try {
    const response = await api.post('/purchase-order-items/search', { purchaseOrderId });
    return response.data || [];
  } catch (error) {
    console.error('Error fetching purchase order items:', error);
    return [];
  }
};

export const getPurchaseOrderItemsByMaterial = async (materialId) => {
  try {
    const response = await api.post('/purchase-order-items/search', { materialId, size: 200 });
    return response.data || [];
  } catch (error) {
    console.error('Error fetching purchase order items by material:', error);
    return [];
  }
};

export const createPurchaseOrderItem = async (itemData) => {
  const response = await api.post('/purchase-order-items/', itemData);
  return response.data;
};

// -----------------------------------------------------------------------
// Linked Purchase Orders for a Sales Order — real backend data only
// -----------------------------------------------------------------------
export const getLinkedPOsForSO = async (soId) => {
  const allPOs = await getPurchaseOrders();
  const linkedPOs = (allPOs || []).filter(p => p.sales_order_id === soId);

  const withItems = await Promise.all(linkedPOs.map(async (po) => {
    const items = await getPurchaseOrderItems(po.purchase_order_id);
    return { ...po, items };
  }));

  return withItems;
};

// Text sanitizer: removes reasoning <think> blocks, markdown bold asterisks, and emojis for ultra-clean UI
const sanitizeAIResponse = (text) => {
  if (!text) return '';
  return text
    .replace(/<think>[\s\S]*?(?:<\/think>|$)/gi, '') // strip any <think> tags or reasoning blocks
    .replace(/\*\*([^*]+)\*\*/g, '$1') // strip markdown bold asterisks
    .replace(/[\u{1F300}-\u{1F9FF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}\u{1F1E0}-\u{1F1FF}\u{1F600}-\u{1F64F}\u{1F680}-\u{1F6FF}]/gu, '') // strip all emojis
    .replace(/✓/g, '')
    .trim();
};

// -----------------------------------------------------------------------
// AI Chat (LLM) — Dual-Mode AI Operations Advisor (Universal & Selective)
// -----------------------------------------------------------------------
export const askAIChatbot = async (question, activeSO = 'SO0200', mode = 'universal') => {
  const response = await api.post('/risks/ask-llm', {
    question: question,
    prompt: question,
    sales_order_id: mode === 'selective' ? activeSO : undefined,
    mode: mode
  });
  const raw = response.data?.answer || response.data?.response;
  if (!raw) {
    throw new Error('AI advisor returned no response');
  }
  return { ...response.data, answer: sanitizeAIResponse(raw) };
};

export default api;
