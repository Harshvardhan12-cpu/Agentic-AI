import { ShieldCheck } from 'lucide-react';

const FLOW_STAGES = [
  {
    num: '01',
    title: 'USER REQUEST',
    subtitle: 'Natural-language goal',
    accent: '#38bdf8',
  },
  {
    num: '02',
    title: 'AI AGENT',
    subtitle: 'Understand intent',
    accent: '#a855f7',
  },
  {
    num: '03',
    title: 'TASK PLANNER',
    subtitle: 'Create step-by-step plan',
    accent: '#22d3ee',
  },
  {
    num: '04',
    title: 'EXECUTION ENGINE',
    subtitle: 'Choose approved tools',
    accent: '#6366f1',
  },
  {
    num: '05',
    title: 'TOOL LAYER',
    subtitle: 'Files • Reports • Projects',
    accent: '#a855f7',
  },
  {
    num: '06',
    title: 'VERIFICATION',
    subtitle: 'Check outputs & errors',
    accent: '#10b981',
  },
  {
    num: '07',
    title: 'RESULTS',
    subtitle: 'Show status & artifacts',
    accent: '#22d3ee',
  },
];

function getStageState(index, status, hasPlan, hasTasks, hasVerifications) {
  const normalized = (status || 'idle').toLowerCase();
  if (normalized === 'idle') return 'idle';
  if (normalized === 'completed') return 'done';
  if (normalized === 'failed') {
    if (index === 6) return 'failed';
    if (hasVerifications && index === 5) return 'failed';
    if (hasTasks && index <= 4) return 'done';
    if (hasPlan && index <= 2) return 'done';
    return index === 0 ? 'done' : 'idle';
  }
  if (normalized === 'folder_access_required') {
    if (index === 0) return 'done';
    if (index === 1) return 'active';
    return 'idle';
  }
  if (normalized === 'approval_required') {
    if (index <= 2) return 'done';
    if (index === 3) return 'active';
    return 'idle';
  }
  if (normalized === 'running') {
    if (index === 0) return 'done';
    if (index === 1 || index === 2) return 'active';
    return 'idle';
  }
  return 'idle';
}

export default function ExecutionFlow({
  status = 'idle',
  hasPlan = false,
  hasTasks = false,
  hasVerifications = false,
  retryCount = 0,
}) {
  return (
    <div className="card" style={{ marginBottom: '20px' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '12px',
          flexWrap: 'wrap',
          marginBottom: '14px',
        }}
      >
        <div>
          <div
            className="mono"
            style={{ fontSize: '0.72rem', color: 'var(--accent-cyan)', letterSpacing: '0.06em' }}
          >
            EXECUTION FLOW
          </div>
          <div style={{ fontSize: '1.05rem', fontWeight: 700, marginTop: '2px' }}>
            From request to verified result
          </div>
        </div>
        {retryCount > 0 && (
          <span className="badge badge-warning mono">Retried ({retryCount}x)</span>
        )}
      </div>

      <div className="flow-grid">
        {FLOW_STAGES.map((stage, idx) => {
          const state = getStageState(idx, status, hasPlan, hasTasks, hasVerifications);
          const isActive = state === 'active';
          const isDone = state === 'done';
          const isFailed = state === 'failed';

          let borderColor = 'rgba(148, 163, 184, 0.18)';
          if (isActive || isDone) borderColor = stage.accent;
          if (isFailed) borderColor = 'var(--danger)';

          return (
            <div
              key={stage.num}
              className={`flow-node ${state}`}
              style={{
                borderColor,
                boxShadow: isActive ? `0 0 0 1px ${stage.accent}44` : undefined,
              }}
            >
              <div
                className="mono"
                style={{
                  fontSize: '0.74rem',
                  fontWeight: 700,
                  color: isFailed ? 'var(--danger)' : stage.accent,
                  marginBottom: '4px',
                }}
              >
                {stage.num}
              </div>
              <div style={{ fontSize: '0.82rem', fontWeight: 700, letterSpacing: '0.02em' }}>
                {stage.title}
              </div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: '2px' }}>
                {stage.subtitle}
              </div>
            </div>
          );
        })}
      </div>

      <div className="flow-safety">
        <ShieldCheck size={15} color="#10b981" style={{ flexShrink: 0 }} />
        <span>
          <strong>Safety controls:</strong> scoped file access • confirmation before destructive actions • action logs • retry and error reporting
        </span>
      </div>
    </div>
  );
}
