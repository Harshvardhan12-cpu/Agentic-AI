/**
 * API client for AutoPilot AI backend.
 * Keeps frontend completely decoupled from agent/tool logic.
 * Never returns fake statistics or fabricated success states.
 */

const API_BASE = '/api';

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: {
        ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
        ...options.headers,
      },
      ...options,
    });
  } catch (err) {
    throw new Error(
      'Cannot reach FastAPI backend at http://127.0.0.1:8000. Ensure "python app.py" is running.'
    );
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    const text = await response.text().catch(() => '');
    try {
      const data = JSON.parse(text);
      detail = data.detail || data.message || detail;
    } catch {
      if (response.status >= 500 && !text) {
        detail =
          'Backend server is not running (Vite proxy returned 500). Start the Python backend with "python app.py".';
      } else if (text) {
        detail = text;
      }
    }
    throw new Error(detail);
  }

  return response.json();
}

export function checkHealth() {
  return request('/health');
}

export function getDashboardStats() {
  return request('/dashboard');
}

export function executeAgentTask(instruction, selectedDirectory = '', approved = false) {
  return request('/agent/execute', {
    method: 'POST',
    body: JSON.stringify({
      instruction,
      selected_directory: selectedDirectory,
      approved,
    }),
  });
}

export function authorizeAgentFolder(folderPath) {
  return request('/agent/authorize-folder', {
    method: 'POST',
    body: JSON.stringify({ folder_path: folderPath }),
  });
}

export function listWorkspaceFiles(folder = '') {
  const query = folder ? `?folder=${encodeURIComponent(folder)}` : '';
  return request(`/files/list${query}`);
}

export function organizeWorkspaceFolder(folder) {
  return request('/files/organize', {
    method: 'POST',
    body: JSON.stringify({ folder }),
  });
}

export function summarizeDocuments(files) {
  const formData = new FormData();
  files.forEach((file) => formData.append('files', file));
  return request('/documents/summarize', {
    method: 'POST',
    body: formData,
  });
}

export function getProjectLocations() {
  return request('/projects/locations');
}

export function browseProjectLocation() {
  return request('/projects/browse', {
    method: 'POST',
  });
}

export function createProject(name, projectType, location = 'workspace') {
  return request('/projects/create', {
    method: 'POST',
    body: JSON.stringify({ name, project_type: projectType, location }),
  });
}

export function getTaskHistory() {
  return request('/history');
}

export function listReports() {
  return request('/reports');
}

export function getReportContent(filename) {
  return request(`/reports/${encodeURIComponent(filename)}`);
}
