export default function StatusBadge({ status }) {
  const normalized = (status || 'idle').toLowerCase();

  let variant = 'badge-neutral';
  if (['success', 'completed', 'done', 'verified'].includes(normalized)) {
    variant = 'badge-success';
  } else if (['running', 'in_progress', 'planning', 'verifying'].includes(normalized)) {
    variant = 'badge-info';
  } else if (['pending', 'queued', 'not_connected'].includes(normalized)) {
    variant = 'badge-warning';
  } else if (['failed', 'error'].includes(normalized)) {
    variant = 'badge-danger';
  }

  return <span className={`badge ${variant}`}>{status || 'Idle'}</span>;
}
