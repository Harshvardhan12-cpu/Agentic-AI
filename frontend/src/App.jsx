import { useEffect, useState } from 'react';
import { Menu, Cpu } from 'lucide-react';
import Sidebar, { NAV_ITEMS } from './components/Sidebar';
import DashboardPage from './pages/DashboardPage';
import AiAgentPage from './pages/AiAgentPage';
import FileOrganizerPage from './pages/FileOrganizerPage';
import DocumentAiPage from './pages/DocumentAiPage';
import ProjectCreatorPage from './pages/ProjectCreatorPage';
import ReportsPage from './pages/ReportsPage';
import TaskHistoryPage from './pages/TaskHistoryPage';
import { checkHealth } from './api/client';

const VALID_PAGES = new Set(NAV_ITEMS.map((item) => item.id));

function getInitialPage() {
  const hash = window.location.hash.replace('#', '');
  return VALID_PAGES.has(hash) ? hash : 'dashboard';
}

export default function App() {
  const [activePage, setActivePage] = useState(getInitialPage);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [backendConnected, setBackendConnected] = useState(false);

  const navigate = (pageId) => {
    if (!VALID_PAGES.has(pageId)) return;
    setActivePage(pageId);
    window.location.hash = pageId;
  };

  useEffect(() => {
    const onHashChange = () => {
      const next = window.location.hash.replace('#', '');
      if (VALID_PAGES.has(next)) {
        setActivePage(next);
      }
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  useEffect(() => {
    let active = true;

    const verifyBackend = () => {
      checkHealth()
        .then(() => {
          if (active) setBackendConnected(true);
        })
        .catch(() => {
          if (active) setBackendConnected(false);
        });
    };

    verifyBackend();
    const intervalId = setInterval(verifyBackend, backendConnected ? 15000 : 3000);
    return () => {
      active = false;
      clearInterval(intervalId);
    };
  }, [backendConnected]);

  const renderPage = () => {
    switch (activePage) {
      case 'agent':
        return <AiAgentPage />;
      case 'files':
        return <FileOrganizerPage />;
      case 'documents':
        return <DocumentAiPage />;
      case 'projects':
        return <ProjectCreatorPage />;
      case 'reports':
        return <ReportsPage backendConnected={backendConnected} />;
      case 'history':
        return <TaskHistoryPage backendConnected={backendConnected} />;
      case 'dashboard':
      default:
        return <DashboardPage onNavigate={navigate} backendConnected={backendConnected} />;
    }
  };

  return (
    <div className="app-layout">
      <Sidebar
        activePage={activePage}
        onNavigate={navigate}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        backendConnected={backendConnected}
      />

      <div className="main-wrapper">
        <header className="mobile-topbar">
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div className="brand-icon" style={{ width: '30px', height: '30px' }}>
              <Cpu size={16} />
            </div>
            <span style={{ fontWeight: 700, fontSize: '0.95rem' }}>AutoPilot AI</span>
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open navigation"
          >
            <Menu size={20} />
          </button>
        </header>

        <main className="main-content">{renderPage()}</main>
      </div>
    </div>
  );
}
