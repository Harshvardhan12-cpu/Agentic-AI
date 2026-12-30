import { useEffect, useState } from 'react';
import { History, RefreshCw } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import { getTaskHistory } from '../api/client';

export default function TaskHistoryPage({ backendConnected }) {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadHistory = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getTaskHistory();
      setTasks(Array.isArray(data.tasks) ? data.tasks : []);
    } catch (err) {
      setError(err.message || 'Backend is not connected yet.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (backendConnected) {
      loadHistory();
    }
  }, [backendConnected]);

  return (
    <div>
      <PageHeader
        title="Task History"
        subtitle="Audit log of executed tasks, plans, tools called, durations, and verification outcomes."
        action={
          <button type="button" className="btn btn-secondary" onClick={loadHistory} disabled={loading}>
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

      <div className="card">
        {tasks.length === 0 ? (
          <EmptyState
            icon={History}
            title="No task history recorded"
            description="Previously executed tasks and their plans, tools called, durations, and statuses will appear here."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Instruction</th>
                  <th>Tools Called</th>
                  <th>Duration</th>
                  <th>Timestamp</th>
                  <th>Status</th>
                  <th>Summary / Errors</th>
                </tr>
              </thead>
              <tbody>
                {tasks.map((task, idx) => (
                  <tr key={task.id || idx}>
                    <td style={{ fontWeight: 500 }}>
                      <div>{task.instruction}</div>
                      {Array.isArray(task.plan) && task.plan.length > 0 && (
                        <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginTop: '4px' }}>
                          Plan: {task.plan.length} step(s)
                        </div>
                      )}
                    </td>
                    <td>
                      {Array.isArray(task.tools_called) && task.tools_called.length > 0 ? (
                        <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap' }}>
                          {task.tools_called.map((tool) => (
                            <span key={tool} className="badge badge-neutral mono">
                              {tool}
                            </span>
                          ))}
                        </div>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="mono" style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                      {task.duration_ms ? `${(task.duration_ms / 1000).toFixed(2)}s` : '—'}
                    </td>
                    <td className="mono" style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                      {task.timestamp || '—'}
                    </td>
                    <td>
                      <StatusBadge status={task.status} />
                    </td>
                    <td style={{ color: 'var(--text-secondary)', maxWidth: '320px' }}>
                      <div>{task.summary || '—'}</div>
                      {Array.isArray(task.errors) && task.errors.length > 0 && (
                        <div style={{ color: '#fca5a5', fontSize: '0.76rem', marginTop: '4px' }}>
                          Errors: {task.errors.join('; ')}
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
