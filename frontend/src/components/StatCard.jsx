export default function StatCard({ label, value, hint, icon: Icon, accentColor = '#6366f1', iconBg = 'rgba(99, 102, 241, 0.14)' }) {
  return (
    <div className="stat-card">
      <div>
        <div className="stat-label">{label}</div>
        <div className="stat-value">{value}</div>
        {hint && <div className="stat-hint">{hint}</div>}
      </div>
      {Icon && (
        <div className="stat-icon" style={{ backgroundColor: iconBg, color: accentColor }}>
          <Icon size={22} />
        </div>
      )}
    </div>
  );
}
