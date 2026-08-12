import React, { useState, useEffect } from 'react';
import { getAuditLogs } from '../services/auditLogService';

const AuditLogPage = () => {
  const [logs, setLogs] = useState([]);
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  useEffect(() => {
    let cancelled = false;
    getAuditLogs().then(rows => { if (!cancelled) setLogs(rows); });
    return () => { cancelled = true; };
  }, []);

  const categories = ['Purchase Orders', 'Suppliers', 'Inventory', 'Sales Orders', 'ML Risk'];

  const handleExportCSV = () => {
    const headers = ['Log ID', 'Timestamp', 'Category', 'Action', 'Performed By', 'Details'];
    const rows = filteredLogs.map(l => [
      l.id,
      l.timestamp,
      l.category,
      `"${l.action.replace(/"/g, '""')}"`,
      `"${l.user.replace(/"/g, '""')}"`,
      `"${l.details.replace(/"/g, '""')}"`
    ]);

    const csvContent = 'data:text/csv;charset=utf-8,' + [headers.join(','), ...rows.map(e => e.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `mrip_audit_log_${new Date().toISOString().slice(0, 10)}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Top navbar "Export Audit CSV" button (Navbar.jsx) dispatches this
  useEffect(() => {
    window.addEventListener('mrip-export-audit-csv', handleExportCSV);
    return () => window.removeEventListener('mrip-export-audit-csv', handleExportCSV);
  });

  const filteredLogs = logs.filter((log) => {
    const matchesCat = categoryFilter === 'All' || log.category?.toLowerCase() === categoryFilter.toLowerCase();
    const q = searchQuery.toLowerCase();
    const matchesSearch =
      !searchQuery ||
      log.id.toLowerCase().includes(q) ||
      log.action.toLowerCase().includes(q) ||
      log.user.toLowerCase().includes(q) ||
      log.details.toLowerCase().includes(q);

    return matchesCat && matchesSearch;
  });

  const totalPages = Math.max(1, Math.ceil(filteredLogs.length / pageSize));
  const startIndex = (currentPage - 1) * pageSize;
  const paginatedLogs = filteredLogs.slice(startIndex, startIndex + pageSize);

  return (
    <div>
      {/* Audit Log Card */}
      <div className="rent-card" style={{ padding: 0, overflow: 'hidden' }}>
        {/* Filter Bar */}
        <div className="filter-bar-gray" style={{ margin: '1.25rem 1.25rem 1rem 1.25rem' }}>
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
              <span style={{ fontSize: '0.82rem', color: '#6B7280' }}>Category:</span>
              <select
                className="filter-select-gray"
                value={categoryFilter}
                onChange={(e) => { setCategoryFilter(e.target.value); setCurrentPage(1); }}
              >
                <option value="All">All ({logs.length})</option>
                {categories.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat} ({logs.filter(l => l.category?.toLowerCase() === cat.toLowerCase()).length})
                  </option>
                ))}
              </select>
            </div>

            {(searchQuery || categoryFilter !== 'All') && (
              <button
                type="button"
                onClick={() => { setSearchQuery(''); setCategoryFilter('All'); setCurrentPage(1); }}
                title="Clear Filters"
                style={{ background: 'transparent', border: 'none', color: '#9CA3AF', cursor: 'pointer', fontSize: '1.1rem', padding: 0 }}
              >
                ×
              </button>
            )}
          </div>
        </div>

        {/* Audit Log Table */}
        <div className="table-wrapper" style={{ margin: 0, borderTop: '1px solid #E5E7EB', borderBottom: '1px solid #E5E7EB', borderLeft: 'none', borderRight: 'none', borderRadius: 0, overflowX: 'auto' }}>
          <table className="grid-table" style={{ width: '100%', minWidth: '1000px' }}>
            <thead>
              <tr>
                <th style={{ position: 'sticky', left: 0, zIndex: 3, background: '#F9FAFB', paddingLeft: '1.25rem', minWidth: '100px' }}>LOG ID</th>
                <th style={{ position: 'sticky', left: '100px', zIndex: 3, background: '#F9FAFB', minWidth: '160px', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>TIMESTAMP</th>
                <th style={{ minWidth: '130px' }}>CATEGORY</th>
                <th style={{ minWidth: '220px' }}>ACTION EVENT</th>
                <th style={{ minWidth: '180px' }}>PERFORMED BY</th>
                <th style={{ minWidth: '300px' }}>OPERATION DETAILS</th>
              </tr>
            </thead>
            <tbody>
              {paginatedLogs.length === 0 ? (
                <tr>
                  <td colSpan="6" style={{ textAlign: 'center', padding: '2.5rem', color: 'var(--text-muted)', fontSize: '13px' }}>
                    No audit log records found matching your active filters.
                  </td>
                </tr>
              ) : (
                paginatedLogs.map((log) => (
                  <tr key={log.id} style={{ background: '#FFFFFF' }}>
                    <td style={{ position: 'sticky', left: 0, zIndex: 2, background: '#FFFFFF', paddingLeft: '1.25rem', fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                      <code className="tag-code" style={{ background: '#F1F5F9', border: '1px solid #E2E8F0', color: '#334155' }}>
                        {log.id}
                      </code>
                    </td>
                    <td style={{ position: 'sticky', left: '100px', zIndex: 2, background: '#FFFFFF', fontSize: '13px', fontWeight: 600, color: '#111827', whiteSpace: 'nowrap', boxShadow: '3px 0 6px -2px rgba(0,0,0,0.08)' }}>
                      {log.timestamp}
                    </td>
                    <td style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}>{log.category}</td>
                    <td style={{ fontSize: '13px', fontWeight: 700, color: '#0F172A' }}>{log.action}</td>
                    <td style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}>{log.user}</td>
                    <td style={{ fontSize: '13px', fontWeight: 500, color: '#374151', lineHeight: 1.5, whiteSpace: 'normal', wordBreak: 'break-word', maxWidth: '420px' }}>
                      {log.details}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Footer */}
        {filteredLogs.length > 0 && (
          <div style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            margin: '1.25rem',
            paddingTop: '1rem',
            borderTop: '1px solid #E5E7EB',
            flexWrap: 'wrap',
            gap: '1rem',
            fontSize: '0.85rem',
            color: '#6B7280'
          }}>
            <div>
              Showing <strong>{startIndex + 1}–{Math.min(startIndex + pageSize, filteredLogs.length)}</strong> of <strong>{filteredLogs.length}</strong> row(s) selected.
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#374151', fontWeight: 600 }}>
                <span>Rows per page</span>
                <select
                  value={pageSize}
                  onChange={(e) => { setPageSize(Number(e.target.value)); setCurrentPage(1); }}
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
                    width: '32px', height: '32px', borderRadius: '8px', border: '1px solid #E5E7EB',
                    background: currentPage === 1 ? '#F9FAFB' : '#FFFFFF',
                    color: currentPage === 1 ? '#D1D5DB' : '#374151',
                    cursor: currentPage === 1 ? 'not-allowed' : 'pointer',
                    display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: '0.8rem'
                  }}
                >
                  «
                </button>
                <button
                  type="button"
                  disabled={currentPage === 1}
                  onClick={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
                  title="Previous Page"
                  style={{
                    width: '32px', height: '32px', borderRadius: '8px', border: '1px solid #E5E7EB',
                    background: currentPage === 1 ? '#F9FAFB' : '#FFFFFF',
                    color: currentPage === 1 ? '#D1D5DB' : '#374151',
                    cursor: currentPage === 1 ? 'not-allowed' : 'pointer',
                    display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: '0.85rem'
                  }}
                >
                  ‹
                </button>
                <button
                  type="button"
                  disabled={currentPage === totalPages}
                  onClick={() => setCurrentPage((prev) => Math.min(totalPages, prev + 1))}
                  title="Next Page"
                  style={{
                    width: '32px', height: '32px', borderRadius: '8px', border: '1px solid #E5E7EB',
                    background: currentPage === totalPages ? '#F9FAFB' : '#FFFFFF',
                    color: currentPage === totalPages ? '#D1D5DB' : '#374151',
                    cursor: currentPage === totalPages ? 'not-allowed' : 'pointer',
                    display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: '0.85rem'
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
                    width: '32px', height: '32px', borderRadius: '8px', border: '1px solid #E5E7EB',
                    background: currentPage === totalPages ? '#F9FAFB' : '#FFFFFF',
                    color: currentPage === totalPages ? '#D1D5DB' : '#374151',
                    cursor: currentPage === totalPages ? 'not-allowed' : 'pointer',
                    display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: '0.85rem'
                  }}
                >
                  »
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default AuditLogPage;
