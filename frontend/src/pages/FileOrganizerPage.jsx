import { useState } from 'react';
import { FolderSearch, Sparkles, File, AlertTriangle } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import EmptyState from '../components/EmptyState';
import { listWorkspaceFiles, organizeWorkspaceFolder } from '../api/client';

export default function FileOrganizerPage() {
  const [folder, setFolder] = useState('workspace');
  const [files, setFiles] = useState([]);
  const [loading, setLoading] = useState(false);
  const [organizing, setOrganizing] = useState(false);
  const [resultMessage, setResultMessage] = useState('');
  const [error, setError] = useState('');

  const handleScan = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setResultMessage('');
    try {
      const data = await listWorkspaceFiles(folder.trim());
      setFiles(Array.isArray(data.files) ? data.files : []);
    } catch (err) {
      setFiles([]);
      setError(err.message || 'Could not scan workspace folder. Backend is not connected.');
    } finally {
      setLoading(false);
    }
  };

  const handleOrganize = async () => {
    setOrganizing(true);
    setError('');
    setResultMessage('');
    try {
      const data = await organizeWorkspaceFolder(folder.trim());
      setResultMessage(data.message || 'Workspace folder organized.');
      if (Array.isArray(data.files)) {
        setFiles(data.files);
      }
    } catch (err) {
      setError(err.message || 'Could not organize folder. Backend is not connected.');
    } finally {
      setOrganizing(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="File Organizer"
        subtitle="Inspect a permitted workspace folder and organize detected files by category."
      />

      <div className="card" style={{ marginBottom: '20px' }}>
        <form onSubmit={handleScan}>
          <div className="form-group">
            <label htmlFor="workspace-folder" className="form-label">
              Permitted Workspace Folder
            </label>
            <input
              id="workspace-folder"
              type="text"
              className="input mono"
              value={folder}
              onChange={(e) => setFolder(e.target.value)}
              placeholder="workspace"
            />
          </div>
          <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
            <button type="submit" className="btn btn-secondary" disabled={loading || !folder.trim()}>
              <FolderSearch size={16} />
              <span>{loading ? 'Scanning...' : 'Scan Folder'}</span>
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleOrganize}
              disabled={organizing || files.length === 0}
            >
              <Sparkles size={16} />
              <span>{organizing ? 'Organizing...' : 'Organize'}</span>
            </button>
          </div>
        </form>
      </div>

      {error && (
        <div className="alert alert-danger">
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
          <span>{error}</span>
        </div>
      )}

      {resultMessage && (
        <div className="alert alert-info">
          <span>{resultMessage}</span>
        </div>
      )}

      <div className="card">
        <div className="card-title">
          <File size={18} color="#22d3ee" />
          <span>Detected Files ({files.length})</span>
        </div>

        {files.length === 0 ? (
          <EmptyState
            icon={FolderSearch}
            title="No files loaded"
            description="Select a folder inside the permitted workspace and click Scan Folder once the backend is connected."
          />
        ) : (
          <div className="stack">
            {files.map((file, idx) => (
              <div key={file.path || idx} className="list-item">
                <div>
                  <div className="mono" style={{ fontSize: '0.86rem' }}>
                    {file.name || file}
                  </div>
                  {file.size !== undefined && (
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                      {file.size} bytes
                    </div>
                  )}
                </div>
                {file.type && <span className="badge badge-neutral">{file.type}</span>}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
