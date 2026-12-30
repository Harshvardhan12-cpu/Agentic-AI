import { useRef, useState } from 'react';
import { Upload, FileText, Sparkles, AlertTriangle, Trash2 } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import EmptyState from '../components/EmptyState';
import ReportTagList from '../components/ReportTagList';
import { summarizeDocuments } from '../api/client';

export default function DocumentAiPage() {
  const fileInputRef = useRef(null);
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [summaries, setSummaries] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleFileChange = (e) => {
    const picked = Array.from(e.target.files || []).filter(
      (f) => f.type === 'application/pdf' || f.name.toLowerCase().endsWith('.pdf')
    );
    if (picked.length > 0) {
      setSelectedFiles((prev) => [...prev, ...picked]);
      setError('');
    }
    e.target.value = '';
  };

  const removeFile = (index) => {
    setSelectedFiles((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleSummarize = async () => {
    if (selectedFiles.length === 0) return;
    setLoading(true);
    setError('');
    setSummaries([]);
    try {
      const data = await summarizeDocuments(selectedFiles);
      setSummaries(Array.isArray(data.summaries) ? data.summaries : []);
    } catch (err) {
      setError(
        err.message ||
          'Unable to summarize PDFs. Connect the Python PyMuPDF + Gemini backend to process uploaded documents.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Document AI"
        subtitle="Upload PDF documents for extraction and summarization powered by PyMuPDF and Gemini 2.5 Flash."
      />

      <div className="card" style={{ marginBottom: '20px' }}>
        <input
          ref={fileInputRef}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          onChange={handleFileChange}
          style={{ display: 'none' }}
        />

        <div
          className="upload-zone"
          role="button"
          tabIndex={0}
          onClick={() => fileInputRef.current?.click()}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click();
          }}
        >
          <Upload size={26} color="#6366f1" style={{ marginBottom: '10px' }} />
          <div style={{ fontWeight: 600, marginBottom: '4px' }}>Click to upload PDF documents</div>
          <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
            Supports one or more .pdf files
          </div>
        </div>

        {selectedFiles.length > 0 && (
          <div style={{ marginTop: '18px' }}>
            <div className="form-label">Selected Documents ({selectedFiles.length})</div>
            <div className="stack" style={{ marginBottom: '16px' }}>
              {selectedFiles.map((file, idx) => (
                <div key={`${file.name}-${idx}`} className="list-item">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <FileText size={16} color="#22d3ee" />
                    <div>
                      <div style={{ fontSize: '0.88rem', fontWeight: 500 }}>{file.name}</div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        {(file.size / 1024).toFixed(1)} KB
                      </div>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="icon-btn"
                    onClick={() => removeFile(idx)}
                    aria-label={`Remove ${file.name}`}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              ))}
            </div>

            <button
              type="button"
              className="btn btn-primary"
              onClick={handleSummarize}
              disabled={loading}
            >
              <Sparkles size={16} />
              <span>{loading ? 'Summarizing...' : 'Summarize'}</span>
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="alert alert-danger">
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
          <span>{error}</span>
        </div>
      )}

      <div className="card">
        <div className="card-title">
          <FileText size={18} color="#10b981" />
          <span>Generated Summaries</span>
        </div>

        {summaries.length === 0 ? (
          <EmptyState
            icon={FileText}
            title="No summaries generated yet"
            description="Upload one or more PDF files and click Summarize once the backend is connected."
          />
        ) : (
          <div className="stack">
            {summaries.map((item, idx) => (
              <div
                key={idx}
                style={{
                  padding: '14px',
                  borderRadius: '10px',
                  backgroundColor: 'var(--bg-input)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px', flexWrap: 'wrap', marginBottom: '8px' }}>
                  <div style={{ fontWeight: 600, color: 'var(--accent-cyan)' }}>
                    {item.filename}
                  </div>
                  <ReportTagList tags={item.tags} />
                </div>
                {item.report_path && (
                  <div className="mono" style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '8px' }}>
                    Report: {item.report_path}
                  </div>
                )}
                <p style={{ fontSize: '0.9rem', color: 'var(--text-primary)', whiteSpace: 'pre-wrap' }}>
                  {item.summary}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
