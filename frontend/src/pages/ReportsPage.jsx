import { useEffect, useMemo, useState } from 'react';
import { FileCheck2, RefreshCw, Download, Eye, Tag, Search } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import ReportTagList from '../components/ReportTagList';
import { getReportContent, listReports } from '../api/client';

export default function ReportsPage({ backendConnected }) {
  const [reports, setReports] = useState([]);
  const [selectedReport, setSelectedReport] = useState(null);
  const [activeTag, setActiveTag] = useState('');
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState('');

  const loadReports = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await listReports();
      const items = Array.isArray(data.reports) ? data.reports : [];
      setReports(items);
      if (items.length > 0 && !selectedReport) {
        handleSelectReport(items[0].filename);
      }
    } catch (err) {
      setError(err.message || 'Unable to load reports.');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectReport = async (filename) => {
    setLoadingDetail(true);
    setError('');
    try {
      const detail = await getReportContent(filename);
      setSelectedReport(detail);
    } catch (err) {
      setError(err.message || 'Unable to read report content.');
    } finally {
      setLoadingDetail(false);
    }
  };

  useEffect(() => {
    if (backendConnected) {
      loadReports();
    }
  }, [backendConnected]);

  const allTags = useMemo(() => {
    const set = new Set();
    reports.forEach((r) => (r.tags || []).forEach((t) => set.add(t)));
    return Array.from(set).sort();
  }, [reports]);

  const filteredReports = useMemo(() => {
    const q = query.trim().toLowerCase();
    return reports.filter((r) => {
      const matchesTag = !activeTag || (r.tags || []).includes(activeTag);
      const matchesQuery =
        !q ||
        r.filename.toLowerCase().includes(q) ||
        (r.title || '').toLowerCase().includes(q) ||
        (r.tags || []).some((t) => t.toLowerCase().includes(q));
      return matchesTag && matchesQuery;
    });
  }, [reports, activeTag, query]);

  const handleDownload = (report) => {
    if (!report?.content) return;
    const blob = new Blob([report.content], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = report.filename || 'report.md';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div>
      <PageHeader
        title="Reports"
        subtitle="Browse, filter by tag, preview, and download generated execution, file, and PDF summary reports."
        action={
          <button type="button" className="btn btn-secondary" onClick={loadReports} disabled={loading}>
            <RefreshCw size={16} />
            <span>{loading ? 'Refreshing...' : 'Refresh'}</span>
          </button>
        }
      />

      {error && backendConnected && (
        <div className="alert alert-warning">
          <span>{error}</span>
        </div>
      )}

      <div className="card" style={{ marginBottom: '20px' }}>
        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', alignItems: 'center', marginBottom: allTags.length > 0 ? '14px' : 0 }}>
          <div style={{ position: 'relative', flex: '1 1 240px' }}>
            <Search size={15} style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
            <input
              type="text"
              className="input"
              style={{ paddingLeft: '36px' }}
              placeholder="Search reports by title, filename, or tag..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          {activeTag && (
            <button type="button" className="btn btn-secondary" onClick={() => setActiveTag('')}>
              Clear Tag: {activeTag}
            </button>
          )}
        </div>

        {allTags.length > 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)', display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
              <Tag size={13} />
              Filter by Tag:
            </span>
            <ReportTagList tags={allTags} activeTag={activeTag} onTagClick={setActiveTag} />
          </div>
        )}
      </div>

      <div className="two-col-grid">
        <div className="card">
          <div className="card-title">
            <FileCheck2 size={18} color="#22d3ee" />
            <span>Generated Reports ({filteredReports.length})</span>
          </div>

          {filteredReports.length === 0 ? (
            <EmptyState
              icon={FileCheck2}
              title="No matching reports"
              description="Run an AI Agent workflow, Document AI summary, or File Organizer report to see tagged reports here."
            />
          ) : (
            <div className="stack">
              {filteredReports.map((item) => {
                const isSelected = selectedReport?.filename === item.filename;
                return (
                  <div
                    key={item.filename}
                    className="list-item"
                    style={{
                      flexDirection: 'column',
                      alignItems: 'stretch',
                      gap: '10px',
                      borderColor: isSelected ? 'var(--accent-primary)' : undefined,
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '8px' }}>
                      <div>
                        <div style={{ fontWeight: 600, fontSize: '0.92rem' }}>{item.title || item.filename}</div>
                        <div className="mono" style={{ fontSize: '0.74rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                          {item.filename} • {(item.size_bytes / 1024).toFixed(1)} KB
                        </div>
                      </div>
                      <StatusBadge status={item.status} />
                    </div>

                    <ReportTagList tags={item.tags} activeTag={activeTag} onTagClick={setActiveTag} />

                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
                      <span className="mono" style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
                        {item.generated_at || item.modified_at}
                      </span>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        style={{ padding: '6px 12px', fontSize: '0.8rem' }}
                        onClick={() => handleSelectReport(item.filename)}
                      >
                        <Eye size={14} />
                        <span>Preview</span>
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px', marginBottom: '14px' }}>
            <div className="card-title" style={{ marginBottom: 0 }}>
              <Eye size={18} color="#10b981" />
              <span>Report Preview</span>
            </div>
            {selectedReport && (
              <button
                type="button"
                className="btn btn-secondary"
                style={{ padding: '6px 12px', fontSize: '0.8rem' }}
                onClick={() => handleDownload(selectedReport)}
              >
                <Download size={14} />
                <span>Download</span>
              </button>
            )}
          </div>

          {loadingDetail ? (
            <div style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>Loading report...</div>
          ) : !selectedReport ? (
            <EmptyState
              icon={Eye}
              title="Select a report"
              description="Click Preview on any generated report to inspect its tags, metadata, and full content."
            />
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              <div>
                <div style={{ fontWeight: 600, fontSize: '1rem', marginBottom: '6px' }}>
                  {selectedReport.title || selectedReport.filename}
                </div>
                <ReportTagList tags={selectedReport.tags} />
              </div>
              <pre
                className="mono"
                style={{
                  whiteSpace: 'pre-wrap',
                  fontSize: '0.82rem',
                  lineHeight: 1.6,
                  color: 'var(--text-primary)',
                  backgroundColor: 'var(--bg-input)',
                  padding: '14px',
                  borderRadius: '10px',
                  border: '1px solid var(--border-subtle)',
                  maxHeight: '540px',
                  overflowY: 'auto',
                }}
              >
                {selectedReport.content}
              </pre>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
