import {
  LayoutDashboard,
  Bot,
  FolderKanban,
  FileText,
  FolderPlus,
  FileCheck2,
  History,
  Cpu,
  X,
} from 'lucide-react';

export const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'agent', label: 'AI Agent', icon: Bot },
  { id: 'files', label: 'File Organizer', icon: FolderKanban },
  { id: 'documents', label: 'Document AI', icon: FileText },
  { id: 'projects', label: 'Project Creator', icon: FolderPlus },
  { id: 'reports', label: 'Reports', icon: FileCheck2 },
  { id: 'history', label: 'Task History', icon: History },
];

export default function Sidebar({ activePage, onNavigate, isOpen, onClose, backendConnected }) {
  return (
    <>
      <div
        className={`sidebar-backdrop ${isOpen ? 'open' : ''}`}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className={`sidebar ${isOpen ? 'open' : ''}`} aria-label="Main Navigation">
        <div className="sidebar-brand">
          <div className="brand-logo">
            <div className="brand-icon">
              <Cpu size={20} />
            </div>
            <div>
              <div className="brand-title">AutoPilot AI</div>
              <div className="brand-subtitle">Autonomous Task Agent</div>
            </div>
          </div>
          {isOpen && (
            <button
              type="button"
              className="icon-btn"
              onClick={onClose}
              aria-label="Close navigation"
            >
              <X size={18} />
            </button>
          )}
        </div>

        <nav className="sidebar-nav">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-item ${isActive ? 'active' : ''}`}
                onClick={() => {
                  onNavigate(item.id);
                  onClose();
                }}
                aria-current={isActive ? 'page' : undefined}
              >
                <Icon size={18} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="connection-pill">
            <span className={`dot ${backendConnected ? 'online' : 'offline'}`} />
            <span>
              {backendConnected ? 'Backend Connected' : 'Backend Not Connected'}
            </span>
          </div>
        </div>
      </aside>
    </>
  );
}
