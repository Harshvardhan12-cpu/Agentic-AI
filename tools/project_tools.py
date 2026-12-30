"""Safe project scaffolding tools restricted to the permitted workspace."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from tools._paths import (
    PathSecurityError,
    WORKSPACE_DIR,
    load_approved_directories,
    resolve_approved_location,
    resolve_workspace_path,
)

# Allow letters, numbers, hyphens, and underscores only (no paths, slashes, or dots)
VALID_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def _build_templates(project_name: str) -> dict[str, dict[str, str]]:
    """Return file maps for supported project templates."""
    return {
        "python": {
            "main.py": (
                f'"""Entry point for {project_name}."""\n\n\n'
                "def main() -> None:\n"
                f'    print("Running {project_name}")\n\n\n'
                'if __name__ == "__main__":\n'
                "    main()\n"
            ),
            "src/__init__.py": f'"""{project_name} package."""\n',
            "tests/test_main.py": (
                "import unittest\n\n"
                "from main import main\n\n\n"
                "class TestMain(unittest.TestCase):\n"
                "    def test_main_runs(self) -> None:\n"
                "        self.assertIsNone(main())\n\n\n"
                'if __name__ == "__main__":\n'
                "    unittest.main()\n"
            ),
            "requirements.txt": "# Add project dependencies here\n",
            ".gitignore": "__pycache__/\n*.pyc\n.venv/\n.env\n",
            "README.md": (
                f"# {project_name}\n\n"
                "A modular Python project scaffolded by AutoPilot AI.\n\n"
                "## Run\n\n"
                "```bash\n"
                "python main.py\n"
                "```\n"
            ),
        },
        "flask": {
            "app.py": (
                f'"""Flask application for {project_name}."""\n\n'
                "import os\n"
                "from flask import Flask, jsonify, render_template\n\n"
                "app = Flask(__name__)\n\n\n"
                '@app.route("/")\n'
                "def index():\n"
                '    return render_template("index.html")\n\n\n'
                '@app.route("/health")\n'
                "def health():\n"
                '    return jsonify({"status": "ok"})\n\n\n'
                'if __name__ == "__main__":\n'
                '    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"\n'
                '    app.run(host="127.0.0.1", port=5000, debug=debug)\n'
            ),
            "templates/index.html": (
                "<!doctype html>\n"
                '<html lang="en">\n'
                "<head>\n"
                '  <meta charset="utf-8" />\n'
                f"  <title>{project_name}</title>\n"
                "</head>\n"
                "<body>\n"
                f"  <h1>{project_name}</h1>\n"
                "  <p>Flask project scaffolded by AutoPilot AI.</p>\n"
                "</body>\n"
                "</html>\n"
            ),
            "static/style.css": "body { font-family: system-ui, sans-serif; margin: 2rem; }\n",
            "requirements.txt": "flask>=3.0.0\npython-dotenv>=1.0.1\n",
            ".env.example": "FLASK_DEBUG=false\n",
            ".gitignore": "__pycache__/\n*.pyc\n.venv/\n.env\n",
            "README.md": (
                f"# {project_name}\n\n"
                "A Flask web application scaffolded by AutoPilot AI.\n\n"
                "## Setup & Run\n\n"
                "```bash\n"
                "pip install -r requirements.txt\n"
                "python app.py\n"
                "```\n"
            ),
        },
        "fastapi": {
            "app.py": (
                f'"""FastAPI service for {project_name}."""\n\n'
                "from fastapi import FastAPI\n\n"
                f'app = FastAPI(title="{project_name}")\n\n\n'
                '@app.get("/health")\n'
                "def health() -> dict[str, str]:\n"
                '    return {"status": "ok"}\n'
            ),
            "requirements.txt": "fastapi>=0.115.0\nuvicorn[standard]>=0.34.0\n",
            ".gitignore": "__pycache__/\n*.pyc\n.venv/\n.env\n",
            "README.md": (
                f"# {project_name}\n\n"
                "A Python FastAPI service scaffolded by AutoPilot AI.\n\n"
                "## Run\n\n"
                "```bash\n"
                "pip install -r requirements.txt\n"
                "uvicorn app:app --reload\n"
                "```\n"
            ),
        },
        "react": {
            "package.json": (
                "{\n"
                f'  "name": "{project_name.lower()}",\n'
                '  "private": true,\n'
                '  "version": "0.1.0",\n'
                '  "type": "module",\n'
                '  "scripts": {\n'
                '    "dev": "vite",\n'
                '    "build": "vite build"\n'
                "  },\n"
                '  "dependencies": {\n'
                '    "react": "^18.3.1",\n'
                '    "react-dom": "^18.3.1"\n'
                "  },\n"
                '  "devDependencies": {\n'
                '    "@vitejs/plugin-react": "^4.3.4",\n'
                '    "vite": "^6.0.5"\n'
                "  }\n"
                "}\n"
            ),
            "index.html": (
                "<!doctype html>\n"
                '<html lang="en">\n'
                "  <head>\n"
                '    <meta charset="UTF-8" />\n'
                f"    <title>{project_name}</title>\n"
                "  </head>\n"
                "  <body>\n"
                '    <div id="root"></div>\n'
                '    <script type="module" src="/src/main.jsx"></script>\n'
                "  </body>\n"
                "</html>\n"
            ),
            "src/App.jsx": (
                "export default function App() {\n"
                "  return (\n"
                '    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem" }}>\n'
                f"      <h1>{project_name}</h1>\n"
                "      <p>React application scaffolded by AutoPilot AI.</p>\n"
                "    </main>\n"
                "  );\n"
                "}\n"
            ),
            "src/main.jsx": (
                "import { StrictMode } from 'react';\n"
                "import { createRoot } from 'react-dom/client';\n"
                "import App from './App.jsx';\n\n"
                "createRoot(document.getElementById('root')).render(\n"
                "  <StrictMode>\n"
                "    <App />\n"
                "  </StrictMode>\n"
                ");\n"
            ),
            ".gitignore": "node_modules/\ndist/\n.env\n",
            "README.md": (
                f"# {project_name}\n\n"
                "A React web application scaffolded by AutoPilot AI.\n\n"
                "## Run\n\n"
                "```bash\n"
                "npm install\n"
                "npm run dev\n"
                "```\n"
            ),
        },
        "langchain": {
            "agent.py": (
                f'"""LangChain agent starter for {project_name}."""\n\n'
                "import os\n"
                "from dotenv import load_dotenv\n"
                "from langchain_google_genai import ChatGoogleGenerativeAI\n\n"
                "load_dotenv()\n\n\n"
                "def build_llm() -> ChatGoogleGenerativeAI:\n"
                '    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""\n'
                '    return ChatGoogleGenerativeAI(model="gemini-2.5-flash", google_api_key=api_key)\n'
            ),
            "requirements.txt": "langchain>=0.3.0\nlangchain-google-genai>=2.1.0\npython-dotenv>=1.0.1\n",
            ".env.example": "GEMINI_API_KEY=your_api_key_here\n",
            ".gitignore": "__pycache__/\n*.pyc\n.venv/\n.env\n",
            "README.md": f"# {project_name}\n\nA LangChain agent project scaffolded by AutoPilot AI.\n",
        },
        "data_science": {
            "pipeline.py": (
                f'"""Data pipeline starter for {project_name}."""\n\n\n'
                "def run_pipeline() -> None:\n"
                f'    print("Running data pipeline for {project_name}")\n\n\n'
                'if __name__ == "__main__":\n'
                "    run_pipeline()\n"
            ),
            "data/.gitkeep": "",
            "requirements.txt": "pandas>=2.2.0\nnumpy>=2.0.0\n",
            ".gitignore": "__pycache__/\n*.pyc\n.venv/\n.env\n",
            "README.md": f"# {project_name}\n\nA Data Science & Analytics project scaffolded by AutoPilot AI.\n",
        },
        "react_auth": {
            "package.json": (
                "{\n"
                f'  "name": "{project_name.lower()}",\n'
                '  "private": true,\n'
                '  "version": "0.1.0",\n'
                '  "type": "module",\n'
                '  "scripts": {\n'
                '    "dev": "vite",\n'
                '    "build": "vite build"\n'
                "  },\n"
                '  "dependencies": {\n'
                '    "react": "^18.3.1",\n'
                '    "react-dom": "^18.3.1"\n'
                "  },\n"
                '  "devDependencies": {\n'
                '    "@vitejs/plugin-react": "^4.3.4",\n'
                '    "vite": "^6.0.5"\n'
                "  }\n"
                "}\n"
            ),
            "index.html": (
                "<!doctype html>\n"
                '<html lang="en">\n'
                "  <head>\n"
                '    <meta charset="UTF-8" />\n'
                f"    <title>{project_name}</title>\n"
                "  </head>\n"
                "  <body>\n"
                '    <div id="root"></div>\n'
                '    <script type="module" src="/src/main.jsx"></script>\n'
                "  </body>\n"
                "</html>\n"
            ),
            "src/context/AuthContext.jsx": (
                "import { createContext, useContext, useState } from 'react';\n\n"
                "const AuthContext = createContext(null);\n\n"
                "export function AuthProvider({ children }) {\n"
                "  const [user, setUser] = useState(null);\n"
                "  const login = (username) => setUser({ username });\n"
                "  const logout = () => setUser(null);\n"
                "  return (\n"
                "    <AuthContext.Provider value={{ user, login, logout }}>\n"
                "      {children}\n"
                "    </AuthContext.Provider>\n"
                "  );\n"
                "}\n\n"
                "export function useAuth() {\n"
                "  return useContext(AuthContext);\n"
                "}\n"
            ),
            "src/pages/LoginPage.jsx": (
                "import { useState } from 'react';\n"
                "import { useAuth } from '../context/AuthContext';\n\n"
                "export default function LoginPage() {\n"
                "  const { login } = useAuth();\n"
                "  const [username, setUsername] = useState('');\n"
                "  const [password, setPassword] = useState('');\n\n"
                "  const handleSubmit = (e) => {\n"
                "    e.preventDefault();\n"
                "    if (username.trim() && password.trim()) login(username.trim());\n"
                "  };\n\n"
                "  return (\n"
                '    <form onSubmit={handleSubmit} style={{ maxWidth: 360, margin: "4rem auto", fontFamily: "system-ui" }}>\n'
                f"      <h2>{project_name} Login</h2>\n"
                '      <input placeholder="Username" value={username} onChange={(e) => setUsername(e.target.value)} style={{ display: "block", width: "100%", marginBottom: 12, padding: 8 }} />\n'
                '      <input type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} style={{ display: "block", width: "100%", marginBottom: 12, padding: 8 }} />\n'
                '      <button type="submit" style={{ padding: "8px 16px" }}>Sign In</button>\n'
                "    </form>\n"
                "  );\n"
                "}\n"
            ),
            "src/pages/DashboardPage.jsx": (
                "import { useAuth } from '../context/AuthContext';\n\n"
                "export default function DashboardPage() {\n"
                "  const { user, logout } = useAuth();\n"
                "  return (\n"
                '    <main style={{ fontFamily: "system-ui", padding: "2rem" }}>\n'
                f"      <h1>{project_name} Dashboard</h1>\n"
                "      <p>Signed in as <strong>{user?.username}</strong></p>\n"
                '      <button type="button" onClick={logout}>Sign Out</button>\n'
                "    </main>\n"
                "  );\n"
                "}\n"
            ),
            "src/App.jsx": (
                "import { AuthProvider, useAuth } from './context/AuthContext';\n"
                "import LoginPage from './pages/LoginPage';\n"
                "import DashboardPage from './pages/DashboardPage';\n\n"
                "function AppRoutes() {\n"
                "  const { user } = useAuth();\n"
                "  return user ? <DashboardPage /> : <LoginPage />;\n"
                "}\n\n"
                "export default function App() {\n"
                "  return (\n"
                "    <AuthProvider>\n"
                "      <AppRoutes />\n"
                "    </AuthProvider>\n"
                "  );\n"
                "}\n"
            ),
            "src/main.jsx": (
                "import { StrictMode } from 'react';\n"
                "import { createRoot } from 'react-dom/client';\n"
                "import App from './App.jsx';\n\n"
                "createRoot(document.getElementById('root')).render(\n"
                "  <StrictMode>\n"
                "    <App />\n"
                "  </StrictMode>\n"
                ");\n"
            ),
            ".gitignore": "node_modules/\ndist/\n.env\n",
            "README.md": (
                f"# {project_name}\n\n"
                "A React application with authentication and dashboard scaffolded by AutoPilot AI.\n\n"
                "## Run\n\n"
                "```bash\n"
                "npm install\n"
                "npm run dev\n"
                "```\n"
            ),
        },
    }


def generate_project_structure(project_type: str, project_name: str) -> dict[str, str]:
    """Return the starter file map for a normalized project type."""
    key = normalize_project_type(project_type)
    templates = _build_templates(project_name)
    if key not in templates:
        raise ValueError(f"Unsupported project type '{project_type}'.")
    return templates[key]


def generate_readme(project_name: str, project_type: str) -> str:
    """Return the README.md content for the given project name and type."""
    structure = generate_project_structure(project_type, project_name)
    return structure.get("README.md", f"# {project_name}\n")


def create_starter_files(project_dir: Path, file_map: dict[str, str]) -> list[str]:
    """Write starter files safely inside project_dir."""
    created_files: list[str] = []
    for rel_file, content in file_map.items():
        file_path = (project_dir / rel_file).resolve()
        if not file_path.is_relative_to(project_dir):
            raise PathSecurityError(f"Invalid template file path: {rel_file}")
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        created_files.append(str(file_path))
    return created_files


def normalize_project_type(project_type: str) -> str:
    """Normalize user-facing project type labels to template keys."""
    lowered = project_type.strip().lower()
    if "flask" in lowered:
        return "flask"
    if "fastapi" in lowered:
        return "fastapi"
    if "react" in lowered and any(k in lowered for k in ("auth", "login", "dashboard")):
        return "react_auth"
    if "react" in lowered:
        return "react"
    if "langchain" in lowered:
        return "langchain"
    if "data science" in lowered or "analytics" in lowered:
        return "data_science"
    if "python" in lowered or "cli" in lowered:
        return "python"
    return lowered


def list_workspace_locations() -> list[dict[str, str]]:
    """Return default workspace and user-approved directories available for project creation."""
    default_ws = resolve_workspace_path("")
    locations: list[dict[str, str]] = [
        {
            "label": f"Default Workspace ({default_ws})",
            "value": str(default_ws),
            "path": str(default_ws),
            "is_default": True,
        }
    ]
    for approved in load_approved_directories():
        if approved != default_ws:
            locations.append(
                {
                    "label": str(approved),
                    "value": str(approved),
                    "path": str(approved),
                    "is_default": False,
                }
            )
    for entry in sorted(default_ws.iterdir(), key=lambda p: p.name.lower()):
        if entry.is_dir() and not entry.name.startswith("."):
            locations.append(
                {
                    "label": f"workspace/{entry.name}",
                    "value": str(entry),
                    "path": str(entry),
                    "is_default": False,
                }
            )
    return locations


def validate_project_name(project_name: str) -> str | None:
    """Return an error message if project_name is invalid or looks like a path."""
    cleaned = project_name.strip()
    if not cleaned:
        return "Project name is required."
    if any(sep in cleaned for sep in ("/", "\\", ":")) or ".." in cleaned:
        return (
            "Enter a folder name only (letters, numbers, hyphens, underscores) — "
            "do not enter a directory path."
        )
    if not VALID_NAME_PATTERN.match(cleaned):
        return (
            "Invalid project name. Use 1-64 letters, numbers, hyphens (-), or underscores (_) "
            "starting with a letter or number."
        )
    return None


def create_project(
    project_name: str,
    project_type: str = "python",
    location: str = "workspace",
) -> dict[str, Any]:
    """
    Create a starter project directory inside a permitted workspace location.

    Never overwrites existing directories or allows arbitrary filesystem access.
    """
    name_error = validate_project_name(project_name)
    if name_error:
        return {"status": "error", "error": name_error}

    cleaned_name = project_name.strip()
    template_key = normalize_project_type(project_type)
    templates = _build_templates(cleaned_name)
    if template_key not in templates:
        return {
            "status": "error",
            "error": (
                f"Unsupported project type '{project_type}'. "
                f"Supported types: {', '.join(sorted(templates.keys()))}."
            ),
        }

    try:
        base_dir = resolve_approved_location(location or "workspace")
    except PathSecurityError as exc:
        return {"status": "error", "error": str(exc)}

    if not base_dir.exists() or not base_dir.is_dir():
        return {
            "status": "error",
            "error": f"Selected location does not exist: '{location}'.",
        }

    project_dir = (base_dir / cleaned_name).resolve()
    if not project_dir.is_relative_to(base_dir.resolve()):
        return {
            "status": "error",
            "error": "Access denied: project directory resolves outside selected location.",
        }

    if project_dir.exists():
        return {
            "status": "error",
            "error": f"Folder '{cleaned_name}' already exists at '{base_dir}'. Existing files were not overwritten.",
            "project_path": str(project_dir),
        }

    created_files: list[str] = []
    try:
        project_dir.mkdir(parents=True, exist_ok=False)
        created_files = create_starter_files(project_dir, templates[template_key])
    except (PathSecurityError, OSError) as exc:
        return {
            "status": "error",
            "project_name": cleaned_name,
            "project_type": template_key,
            "project_path": str(project_dir),
            "created_files": created_files,
            "error": f"Failed to scaffold project: {exc}",
        }

    return {
        "status": "success",
        "project_name": cleaned_name,
        "project_type": template_key,
        "project_path": str(project_dir),
        "created_files": created_files,
        "message": f"Created {template_key} project '{cleaned_name}' at '{project_dir}'.",
    }
