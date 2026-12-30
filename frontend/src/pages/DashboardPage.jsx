import { useEffect, useState } from 'react';
import { Activity, CheckCircle2, XCircle, Terminal, RefreshCw } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import ExecutionFlow from '../components/ExecutionFlow';
import { getDashboardStats } from '../api/client';

export default function DashboardPage({ onNavigate, backendConnected }) {
  const [stats, setStats] = useState({
    total_tasks: 0,
    successful_tasks: 0,
    failed_tasks: 0,
    recent_activities: [],
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadDashboard = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getDashboardStats();
      setStats({
        total_tasks: data.total_tasks ?? 0,
        successful_tasks: data.successful_tasks ?? 0,
        failed_tasks: data.failed_tasks ?? 0,
        recent_activities: Array.isArray(data.recent_activities) ? data.recent_activities : [],
      });
    } catch (err) {
      setError(err.message || 'Backend API is not connected yet.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (backendConnected) {
      loadDashboard();
    }
  }, [backendConnected]);

  return (
    <div>
      <PageHeader
        title="Welcome to AutoPilot AI"
        subtitle="Autonomous Computer Task Agent — plan, execute, and verify multi-step workflows inside your workspace."
        action={
          <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-secondary" onClick={loadDashboard} disabled={loading}>
              <RefreshCw size={16} />
              <span>{loading ? 'Refreshing...' : 'Refresh'}</span>
            </button>
            <button type="button" className="btn btn-primary" onClick={() => onNavigate('agent')}>
              Launch AI Agent
            </button>
          </div>
        }
      />

      {!backendConnected && (
        <div className="alert alert-info">
          <span>
            Backend server is not connected yet. Metrics below reflect live state (0 executed tasks) until the Python API is started.
          </span>
        </div>
      )}

      {error && backendConnected && (
        <div className="alert alert-warning">
          <span>{error}</span>
        </div>
      )}

      <div className="stats-grid">
        <StatCard
          label="Total Tasks Executed"
          value={stats.total_tasks}
          hint="Verified runs recorded by backend"
          icon={Activity}
          accentColor="#6366f1"
          iconBg="rgba(99, 102, 241, 0.14)"
        />
        <StatCard
          label="Successful Tasks"
          value={stats.successful_tasks}
          hint="Completed & verified workflows"
          icon={CheckCircle2}
          accentColor="#10b981"
          iconBg="rgba(16, 185, 129, 0.14)"
        />
        <StatCard
          label="Failed Tasks"
          value={stats.failed_tasks}
          hint="Tasks requiring attention"
          icon={XCircle}
          accentColor="#ef4444"
          iconBg="rgba(239, 68, 68, 0.14)"
        />
      </div>

      <ExecutionFlow />

      <div className="card">
        <div className="card-title">
          <Terminal size={18} color="#22d3ee" />
          <span>Recent Agent Activities</span>
        </div>

        {stats.recent_activities.length === 0 ? (
          <EmptyState
            icon={Activity}
            title="No agent activities yet"
            description="Once the backend is connected and you run tasks in the AI Agent, File Organizer, Document AI, or Project Creator, live activity logs will appear here."
          />
        ) : (
          <div className="stack">
            {stats.recent_activities.map((item, index) => (
              <div key={item.id || index} className="list-item">
                <div>
                  <div style={{ fontWeight: 500 }}>{item.instruction || item.title}</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                    {item.timestamp || 'Recorded'}
                  </div>
                </div>
                <StatusBadge status={item.status} />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
