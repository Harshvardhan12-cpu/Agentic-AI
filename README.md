# AutoPilot AI – Autonomous Computer Task Agent

AutoPilot AI is a cross-platform agentic workflow application built with **React**, **FastAPI**, **LangChain**, **LangGraph**, **Gemini 2.5 Flash**, and **PyMuPDF**.

## Cross-Platform Workspace

No hardcoded user paths are required. By default, AutoPilot AI detects your OS and creates its workspace inside your `Documents` folder using `pathlib`:

- **Windows:** `%USERPROFILE%\Documents\AutoPilotAI\workspace`
- **Linux / macOS:** `~/Documents/AutoPilotAI/workspace`

Reports and task history are stored under `Documents/AutoPilotAI/reports`. You can also select any non-system folder on your computer using the **Browse Folder** button in the **Project Creator** page, and browse/filter tagged reports in the **Reports** tab.

---

## Execution Flow & Safety Controls

```mermaid
flowchart LR
  U["01 User Request"] --> A["02 AI Agent (Intent)"]
  A --> P["03 Task Planner"]
  P --> E["04 Execution Engine"]
  E --> T["05 Tool Layer (Files / Reports / Projects)"]
  T --> V["06 Verification"]
  V -->|Pass| R["07 Results & Tagged Report"]
  V -->|Retry once on failure| E
```

- **Scoped file access:** Only approved workspace and user-authorized directories can be accessed.
- **Confirmation before destructive actions:** Moving, organizing, or renaming files pauses for human approval.
- **Action logs & tagged reports:** Every run records execution history and generates Markdown reports with structured tags (`execution-report`, `pdf-summary`, `file-report`, status, and tools used).
- **Retry & error reporting:** Verification failures automatically retry once before producing the final report.

---

## Setup Instructions

### 1. Clone & Configure Environment
```bash
git clone <your-repo-url>
cd AutoPilot-AI
```

Copy `.env.example` to `.env` and set your Gemini API key:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

### 2. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 3. Install Frontend Dependencies
```bash
npm run install:frontend
```

### 4. Run Backend & Frontend
In one terminal:
```bash
npx concurrently "python app.py" "npm run dev"
```
Or in two separate terminals:
- Terminal 1: `python app.py` (FastAPI on `http://127.0.0.1:8000`)
- Terminal 2: `npm run dev` (React Vite on `http://localhost:5173`)

### 5. Run Unit Tests
```bash
python -m unittest discover -s tests -v
```
