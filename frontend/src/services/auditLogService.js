// ==============================================================================
// MRIP - Central System Audit Log Service
// Reads the real backend-persisted audit trail (GET /audit-logs/). Logging
// itself happens server-side, inside the actual mutation endpoints, so every
// real action is recorded regardless of whether it came from this UI, a
// different client, or a direct API call.
// ==============================================================================

import api from './api';

export const getAuditLogs = async () => {
  try {
    const response = await api.get('/audit-logs/');
    const rows = Array.isArray(response.data) ? response.data : [];
    return rows.map(r => ({
      id: r.audit_id,
      timestamp: r.created_at ? new Date(r.created_at).toLocaleString('en-US', { hour12: false }) : '',
      category: r.category,
      action: r.action,
      user: r.performed_by,
      details: r.details,
      severity: r.severity
    }));
  } catch (error) {
    console.error('Error fetching audit logs:', error);
    return [];
  }
};
