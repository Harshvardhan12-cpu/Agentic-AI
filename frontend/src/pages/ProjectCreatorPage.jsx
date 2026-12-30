import { useEffect, useState } from 'react';
import {
  FolderPlus,
  FolderOpen,
  FolderSearch,
  Home,
  AlertTriangle,
  CheckCircle2,
} from 'lucide-react';
import PageHeader from '../components/PageHeader';
import {
  browseProjectLocation,
  createProject,
  getProjectLocations,
} from '../api/client';

const PROJECT_TYPES = [
  'Python FastAPI Service',
  'React Web Application',
  'LangChain Agent Project',
  'Data Science & Analytics',
  'Python CLI Utility',
];

const VALID_FOLDER_NAME = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/;

function validateFolderName(name) {
  const trimmed = name.trim();
  if (!trimmed) return 'Project name is required.';
  if (trimmed.includes('/') || trimmed.includes('\\') || trimmed.includes(':') || trimmed.includes('..')) {
    return 'Enter a folder name only (letters, numbers, hyphens, underscores) — do not enter a complete directory path.';
  }
  if (!VALID_FOLDER_NAME.test(trimmed)) {
    return 'Invalid folder name. Use letters, numbers, hyphens (-), or underscores (_) starting with a letter or number.';
  }
  return '';
}

export default function ProjectCreatorPage() {
  const [projectName, setProjectName] = useState('');
  const [nameError, setNameError] = useState('');
  const [defaultWorkspace, setDefaultWorkspace] = useState('workspace');
  const [locations, setLocations] = useState([
    { label: 'Default Workspace', value: 'workspace', path: 'workspace', is_default: true },
  ]);
  const [projectLocation, setProjectLocation] = useState('workspace');
  const [projectType, setProjectType] = useState(PROJECT_TYPES[0]);
  const [browsing, setBrowsing] = useState(false);
  const [creating, setCreating] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const loadLocations = async () => {
    try {
      const data = await getProjectLocations();
      if (data.default_workspace) {
        setDefaultWorkspace(data.default_workspace);
      }
      if (Array.isArray(data.locations) && data.locations.length > 0) {
        setLocations(data.locations);
        if (!data.locations.some((loc) => loc.value === projectLocation)) {
          setProjectLocation(data.locations[0].value);
        }
      }
    } catch {
      // Keep fallback default workspace until backend is connected
    }
  };

  useEffect(() => {
    loadLocations();
  }, []);

  const selectedLocationObj =
    locations.find((loc) => loc.value === projectLocation) || {
      label: projectLocation,
      value: projectLocation,
      path: projectLocation,
    };

  const handleNameChange = (value) => {
    setProjectName(value);
    if (value.trim()) {
      setNameError(validateFolderName(value));
    } else {
      setNameError('');
    }
  };

  const handleBrowseFolder = async () => {
    setBrowsing(true);
    setError('');
    try {
      const data = await browseProjectLocation();
      if (data.status === 'success' && data.path) {
        if (Array.isArray(data.locations)) {
          setLocations(data.locations);
        }
        setProjectLocation(data.path);
      }
    } catch (err) {
      setError(err.message || 'Unable to open folder picker.');
    } finally {
      setBrowsing(false);
    }
  };

  const handleUseDefaultWorkspace = () => {
    setProjectLocation(defaultWorkspace || 'workspace');
    setError('');
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    const trimmed = projectName.trim();
    const validationErr = validateFolderName(trimmed);
    if (validationErr) {
      setNameError(validationErr);
      return;
    }

    if (!projectLocation) {
      setError('Please select a project location.');
      return;
    }

    setCreating(true);
    setError('');
    setResult(null);

    try {
      const data = await createProject(trimmed, projectType, projectLocation);
      setResult(data);
      loadLocations();
    } catch (err) {
      setError(
        err.message ||
          'Unable to create project. Ensure the FastAPI backend is running.'
      );
    } finally {
      setCreating(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Project Creator"
        subtitle="Scaffold a structured project inside the default AutoPilotAI workspace or a folder you select."
      />

      <div className="card" style={{ maxWidth: '680px' }}>
        <form onSubmit={handleCreate}>
          <div className="form-group">
            <label htmlFor="project-name" className="form-label">
              Project Name
            </label>
            <input
              id="project-name"
              type="text"
              className="input"
              placeholder="e.g., Parking_System or ReactTest"
              value={projectName}
              onChange={(e) => handleNameChange(e.target.value)}
            />
            {nameError ? (
              <div style={{ color: '#fca5a5', fontSize: '0.8rem', marginTop: '6px' }}>
                {nameError}
              </div>
            ) : (
              <div style={{ color: 'var(--text-muted)', fontSize: '0.78rem', marginTop: '6px' }}>
                Folder name only: letters, numbers, hyphens (-), and underscores (_).
              </div>
            )}
          </div>

          <div className="form-group">
            <label htmlFor="project-location" className="form-label">
              Project Location
            </label>

            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', marginBottom: '10px' }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleBrowseFolder}
                disabled={browsing}
              >
                <FolderSearch size={16} />
                <span>{browsing ? 'Opening Picker...' : 'Browse Folder'}</span>
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleUseDefaultWorkspace}
              >
                <Home size={16} />
                <span>Use Default Workspace</span>
              </button>
            </div>

            <select
              id="project-location"
              className="select"
              value={projectLocation}
              onChange={(e) => setProjectLocation(e.target.value)}
            >
              {locations.map((loc) => (
                <option key={loc.value} value={loc.value}>
                  {loc.label}
                </option>
              ))}
            </select>

            <div
              className="mono"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                fontSize: '0.78rem',
                color: 'var(--text-secondary)',
                marginTop: '8px',
                padding: '8px 10px',
                borderRadius: '8px',
                backgroundColor: 'var(--bg-input)',
                border: '1px solid var(--border-subtle)',
                wordBreak: 'break-all',
              }}
            >
              <FolderOpen size={14} color="#22d3ee" style={{ flexShrink: 0 }} />
              <span>Selected directory: {selectedLocationObj?.path || projectLocation}</span>
            </div>
          </div>

          <div className="form-group">
            <label htmlFor="project-type" className="form-label">
              Project Type
            </label>
            <select
              id="project-type"
              className="select"
              value={projectType}
              onChange={(e) => setProjectType(e.target.value)}
            >
              {PROJECT_TYPES.map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </select>
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            disabled={creating || !projectName.trim() || Boolean(nameError)}
          >
            <FolderPlus size={16} />
            <span>{creating ? 'Creating Project...' : 'Create Project'}</span>
          </button>
        </form>

        {error && (
          <div className="alert alert-danger" style={{ marginTop: '18px', marginBottom: 0 }}>
            <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{error}</span>
          </div>
        )}

        {result && (
          <div className="alert alert-info" style={{ marginTop: '18px', marginBottom: 0 }}>
            <CheckCircle2 size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
            <div style={{ width: '100%' }}>
              <div>
                <strong>Project created:</strong>{' '}
                <span className="mono">{result.path || result.name}</span>
              </div>
              {Array.isArray(result.created_files) && result.created_files.length > 0 && (
                <div style={{ fontSize: '0.8rem', marginTop: '6px', color: 'var(--text-secondary)' }}>
                  Generated {result.created_files.length} starter file(s).
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
