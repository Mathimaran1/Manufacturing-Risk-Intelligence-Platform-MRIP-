// ==============================================================================
// MRIP - Supplier Directory Helper
// Suppliers authenticate for real via POST /auth/login now (see LoginModal.jsx).
// ==============================================================================

import api from './api';
import { getSuppliers } from './mripService';

let supplierDirectoryPromise = null;

// Used AFTER a supplier has logged in, to enrich the session with
// supplier_name/trust_score — POST /suppliers/search requires a token, which
// exists by that point.
const fetchSupplierDirectory = () => {
  if (!supplierDirectoryPromise) {
    supplierDirectoryPromise = getSuppliers().catch(() => []);
  }
  return supplierDirectoryPromise;
};

export const getSupplierDirectory = () => fetchSupplierDirectory();

// Used BEFORE login, to populate the quick-login button row on LoginModal —
// there's no token yet at that point, so this hits the dedicated
// unauthenticated GET /suppliers/quick-directory endpoint instead.
export const getQuickLoginSuppliers = () =>
  api.get('/suppliers/quick-directory').then(res => res.data).catch(() => []);
