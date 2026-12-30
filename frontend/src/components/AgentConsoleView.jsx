export default function AgentConsoleView({
  instruction = '',
  status = 'idle',
  plan = [],
  tasks = [],
  verifications = [],
  reportPath = '',
}) {
  const checklistItems =
    tasks.length > 0
      ? tasks.map((t, idx) => ({
          id: t.id || idx,
          label: t.name || t.description || t.tool,
          status: t.status || 'pending',
        }))
      : plan.map((p, idx) => ({
          id: p.id || idx,
          label: typeof p === 'string' ? p : p.description || p.title || p.tool,
          status: status === 'running' ? 'running' : 'pending',
        }));

  const completedCount = checklistItems.filter((item) => item.status === 'completed').length;
  const totalCount = checklistItems.length;
  const verifiedCount = verifications.filter((v) => v.verified).length;

  const consoleLines = [];
  if (instruction) {
    consoleLines.push({ symbol: '>', text: 'Request received', tone: 'info' });
  }
  if (plan.length > 0) {
    consoleLines.push({
      symbol: '✓',
      text: `Plan created: ${plan.length} action${plan.length === 1 ? '' : 's'}`,
      tone: 'success',
    });
  }
  tasks.forEach((t) => {
    if (t.status === 'completed') {
      consoleLines.push({ symbol: '✓', text: t.name || t.tool, tone: 'success' });
    } else if (t.status === 'pending_approval') {
      consoleLines.push({ symbol: '•', text: `Awaiting approval: ${t.name || t.tool}`, tone: 'warning' });
    } else if (t.status === 'failed') {
      const err = t.output?.error ? ` (${t.output.error})` : '';
      consoleLines.push({ symbol: '✗', text: `${t.name || t.tool}${err}`, tone: 'danger' });
    } else {
      consoleLines.push({ symbol: '…', text: t.name || t.tool, tone: 'info' });
    }
  });
  verifications.forEach((v) => {
    consoleLines.push({
      symbol: v.verified ? '✓' : '✗',
      text: v.explanation,
      tone: v.verified ? 'success' : 'danger',
    });
  });
  if (reportPath) {
    consoleLines.push({ symbol: '✓', text: 'Summary report saved', tone: 'success' });
  }

  const normalizedStatus = (status || 'idle').toUpperCase();
  const isCompleted = status === 'completed';
  const isFailed = status === 'failed';
  const bannerColor = isCompleted
    ? 'var(--success)'
    : isFailed
    ? 'var(--danger)'
    : status === 'approval_required' || status === 'folder_access_required'
    ? 'var(--warning)'
    : 'var(--info)';

  const verificationText =
    verifications.length > 0
      ? `${verifiedCount}/${verifications.length} VERIFIED`
      : totalCount > 0
      ? `${completedCount}/${totalCount} STEPS`
      : 'READY';

  return (
    <div className="two-col-grid" style={{ marginBottom: '20px' }}>
      <div className="console-panel">
        <div className="console-eyebrow" style={{ color: 'var(--info)' }}>
          USER INSTRUCTION
        </div>
        <div
          style={{
            fontSize: '1.15rem',
            fontWeight: 700,
            lineHeight: 1.4,
            color: instruction ? 'var(--text-primary)' : 'var(--text-muted)',
            marginBottom: '18px',
          }}
        >
          {instruction ? `“${instruction}”` : 'Submit an instruction above to start the agent.'}
        </div>

        <div className="console-eyebrow" style={{ color: '#a855f7', marginBottom: '12px' }}>
          EXECUTION CHECKLIST
        </div>

        {checklistItems.length === 0 ? (
          <div style={{ fontSize: '0.86rem', color: 'var(--text-muted)' }}>
            Planned subtasks will appear here as a live checklist.
          </div>
        ) : (
          <div className="stack" style={{ gap: '10px' }}>
            {checklistItems.map((item) => {
              let dotColor = 'var(--text-muted)';
              if (item.status === 'completed') dotColor = 'var(--success)';
              else if (item.status === 'failed') dotColor = 'var(--danger)';
              else if (item.status === 'pending_approval') dotColor = 'var(--warning)';
              else if (item.status === 'running') dotColor = 'var(--info)';

              return (
                <div
                  key={item.id}
                  style={{ display: 'flex', alignItems: 'center', gap: '12px', fontSize: '0.9rem' }}
                >
                  <span
                    style={{
                      width: '12px',
                      height: '12px',
                      borderRadius: '999px',
                      backgroundColor: dotColor,
                      flexShrink: 0,
                    }}
                  />
                  <span style={{ color: 'var(--text-primary)' }}>{item.label}</span>
                </div>
              );
            })}
          </div>
        )}
      </div>

      <div className="console-panel" style={{ borderColor: 'rgba(56, 189, 248, 0.45)' }}>
        <div className="console-eyebrow" style={{ color: 'var(--info)' }}>
          AGENT CONSOLE
        </div>

        <div className="terminal-box">
          <div className="terminal-dots">
            <span style={{ backgroundColor: '#f472b6' }} />
            <span style={{ backgroundColor: '#fbbf24' }} />
            <span style={{ backgroundColor: '#10b981' }} />
          </div>

          <div className="terminal-lines mono">
            {consoleLines.length === 0 ? (
              <div style={{ color: 'var(--text-muted)' }}>&gt; Waiting for instruction...</div>
            ) : (
              consoleLines.map((line, idx) => {
                let color = 'var(--info)';
                if (line.tone === 'success') color = 'var(--success)';
                else if (line.tone === 'warning') color = 'var(--warning)';
                else if (line.tone === 'danger') color = 'var(--danger)';

                return (
                  <div key={idx} style={{ color }}>
                    {line.symbol} {line.text}
                  </div>
                );
              })
            )}
          </div>
        </div>

        <div
          className="console-status-bar mono"
          style={{
            borderColor: bannerColor,
            color: bannerColor,
          }}
        >
          STATUS: {normalizedStatus} • {verificationText}
        </div>
      </div>
    </div>
  );
}
