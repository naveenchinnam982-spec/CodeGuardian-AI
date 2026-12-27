# CodeGuardian AI

![React](https://img.shields.io/badge/Frontend-React%20%2B%20TypeScript-38bdf8)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%2B%20Python-0ea5e9)
![Gemini](https://img.shields.io/badge/AI-Google%20Gemini%20SDK-22d3ee)
![License](https://img.shields.io/badge/Status-Production%20Ready-emerald)

**Write Better Code. Detect Bugs. Build Secure Software.**

**Live Website:** https://codefix982.netlify.app

**Project Description:** CodeFix982 is an AI-powered code analysis and security review platform that helps developers detect bugs, identify potential security issues, review code quality, and explore suggested fixes using static analysis tools and Google Gemini.

CodeGuardian AI is a full-stack AI code review, static analysis, and security auditing platform built with React, TypeScript, Monaco Editor, FastAPI, SQLAlchemy, Alembic, and the official Google Gen AI Python SDK (`google-genai`). It combines real local static analyzers (**Python AST**, **Ruff**, **Bandit**, and JS/TS static rules/ESLint) with real **Google Gemini** analysis — never fabricating AI output or dashboard statistics.

---

## Features

- **Database-Backed Dashboard**: Real metrics computed from persisted scan records (total analyses, bugs, critical security findings, quality score, language & severity distributions, activity timeline). Displays an empty state when no scans exist.
- **Universal Automatic Language Detection**: No manual language selection required. Detects **25 languages/formats** (Python, Java, C, C++, JavaScript, TypeScript, HTML, CSS, PHP, Go, Rust, Kotlin, Swift, C#, Ruby, SQL, Dart, Shell/Bash, JSON, YAML, XML, JSX, TSX, Vue, React) using file extension, shebang, parser checks, and syntax scoring — plus **extension-vs-syntax conflict detection**, **mixed-language detection** (`HTML+JS+CSS`, `PHP+HTML`, `Vue SFC`), **framework detection**, and honest **Language Not Recognized** handling.
- **Universal Error Analyzer & Auto Fixer**: Combines **Python AST**, **Ruff**, **Bandit**, **Pyright** (if installed), **Node.js `node --check`** (syntax-only, zero execution), **TypeScript `tsc`** (if installed), **ESLint** (if configured), **javac / gcc / g++ / clang** (if installed), **HTML structural parser**, **CSS syntax checker**, **JSON/YAML/XML parsers**, and Gemini AI. Includes **Fix All Errors**, **Fix Individual Error**, **Side-by-Side Diff**, **Download Corrected File**, **Monaco squiggle error markers**, and **VERIFY FIXED CODE** (comparing issues before/after/fixed/remaining/new).
- **Prompt Injection Defense**: Submitted source code is delimited inside `<untrusted_source_code>` tags and treated strictly as untrusted data.
- **7 Analysis Modes**: Complete Code Review, Bug Detection, Security Analysis, Performance Analysis, Code Quality Analysis, Code Optimization, and Code Explanation (with time/space complexity & line-by-line walkthrough).
- **Real Static Analysis + AI Merge**: Clearly distinguishes **Confirmed static analysis**, **AI identified**, and **Informational suggestion** findings, reporting honest status for unavailable or unsupported tools.
- **AI Code Fixer & Diff Preview**: Side-by-side Monaco Diff Editor before applying any suggested fix. Never overwrites user code automatically.
- **Public GitHub Repository Scanner**: Validates strict `https://github.com/<owner>/<repo>` URLs, lists supported source files via the GitHub REST API, analyzes selected files, and exports reports without executing code.
- **Hardened ZIP Archive Analyzer**: Size limits, entry limits, symlink rejection, path-traversal protection, zip-bomb protection, temporary-file cleanup, and zero code execution.
- **Contextual AI Chat Assistant**: Grounded strictly in the current editor code and detected findings.
- **Analysis History & Privacy Controls**: Search and filter past runs, opt-in source storage (off by default), delete stored source code only, delete single records, or clear all history with confirmation.
- **Report Exports**: Download real **PDF** (ReportLab), **Markdown**, and **JSON** analysis reports.

---

## Architecture

```text
codeguardian-ai/
├── frontend/               # React + TypeScript + Vite + Tailwind + Monaco + Recharts
│   └── src/
│       ├── components/     # ResultsPanel, CodeDiffModal, AIChatDrawer, SeverityBadge
│       ├── hooks/          # Backend health & AI status context
│       ├── layouts/        # Collapsible sidebar & mobile navigation
│       ├── pages/          # Dashboard, Analyze, Repo, Security, Optimizer, History, Reports, Settings
│       ├── services/       # Typed FastAPI API client
│       └── types/          # Shared TypeScript interfaces matching backend schemas
├── backend/                # FastAPI + SQLAlchemy + Alembic + google-genai
│   ├── alembic/            # Database migrations (SQLite & PostgreSQL ready)
│   ├── app/
│   │   ├── analyzers/      # Python AST, Ruff, Bandit, JS/TS static rules & ESLint
│   │   ├── api/            # Organized FastAPI routers
│   │   ├── core/           # Config, database, logging, rate-limit & security headers middleware
│   │   ├── models/         # SQLAlchemy Analysis & AnalysisFile models
│   │   ├── schemas/        # Pydantic v2 validation schemas
│   │   ├── security/       # Safe ZIP extractor & strict GitHub URL validator
│   │   └── services/       # Abstract AIProvider, GeminiProvider, GitHub, Analysis & Report services
│   └── tests/              # Pytest + HTTPX test suite
├── docker-compose.yml      # Full stack with PostgreSQL
└── start-local.bat         # One-click Windows local launcher
```

---

## Screenshots

> Add your own local screenshots here after starting the application (none are pre-populated to avoid fabricated assets).

---

## Quick Start (Local Development)

### Windows One-Click Launcher
Double-click or run:
```bat
start-local.bat
```

### Manual Backend Setup
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # On macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # On macOS/Linux: cp .env.example .env
# Edit backend/.env and set GEMINI_API_KEY
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Manual Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Local URLs:
- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000`
- Interactive API Docs (Swagger): `http://localhost:8000/docs`

---

## Environment Configuration (`backend/.env`)

| Variable | Description | Default |
|---|---|---|
| `GEMINI_API_KEY` | Google Gemini API key from Google AI Studio. Leave blank for static-analysis-only mode. | *(empty)* |
| `GEMINI_MODEL` | Optional explicit Gemini model name (auto-detects supported model when blank) | *(auto-detect)* |
| `AI_PROVIDER` | AI provider identifier (`gemini`) | `gemini` |
| `DATABASE_URL` | SQLAlchemy DB URL (SQLite local, PostgreSQL prod) | `sqlite:///./codeguardian.db` |
| `MAX_CODE_SIZE` | Max submitted source bytes | `100000` |
| `MAX_UPLOAD_SIZE_MB` | Max archive upload size (MB) | `10` |
| `MAX_ZIP_FILES` | Max supported source files per ZIP | `100` |
| `MAX_ZIP_EXTRACTED_MB` | Max extracted archive size (zip-bomb limit) | `25` |
| `RATE_LIMIT_PER_MINUTE` | Per-IP rate limit on mutating `/api/*` requests | `30` |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins | `http://localhost:5173,http://127.0.0.1:5173` |

> Never put `GEMINI_API_KEY` in frontend `.env` files or expose it to the browser.

---

## Running Tests

### Backend Tests (Pytest + HTTPX)
```bash
cd backend
.venv\Scripts\python -m pytest -v
```

### Frontend Tests (Vitest + React Testing Library)
```bash
cd frontend
npm test
npm run build
```

---

## Production Deployment (GitHub + Render + Netlify)

### 1. Push to GitHub (Secret-Safe)
Before committing, verify no `.env` files or SQLite databases are staged (`.gitignore` already excludes them):
```bash
git init
git add .
git status
# Confirm backend/.env, frontend/.env.local, node_modules, dist, and *.db do NOT appear
git commit -m "Prepare CodeGuardian AI for production deployment"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

### 2. Deploy Backend on Render (FastAPI)
A Render Blueprint is included at [render.yaml](render.yaml).

**Option A — Render Blueprint:**
1. In Render, click **New → Blueprint** and connect your GitHub repository.
2. Render automatically reads `render.yaml` (`rootDir: backend`, `healthCheckPath: /api/health`).
3. Fill in the secret values prompted by Render:
   - `GEMINI_API_KEY`: Your Google AI Studio key *(backend-only!)*
   - `ALLOWED_ORIGINS`: Your Netlify URL once created (e.g. `https://your-site.netlify.app`, no trailing slash)
   - `ALLOWED_ORIGIN_REGEX` *(optional)*: e.g. `^https://[a-z0-9-]+--your-site\.netlify\.app$` for deploy previews

**Option B — Manual Web Service:**
- **Root Directory:** `backend`
- **Runtime:** Python (`runtime.txt` pins `python-3.12.8`)
- **Build Command:** `pip install --upgrade pip && pip install -r requirements.txt`
- **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/api/health`
- **Persistent Database (recommended):** Provision a Render PostgreSQL instance and set `DATABASE_URL` to its Internal Database URL (`postgres://` URLs are auto-normalized to `postgresql://` for SQLAlchemy 2.x).

### 3. Deploy Frontend on Netlify (React + Vite)
SPA routing and security headers are pre-configured in [frontend/netlify.toml](frontend/netlify.toml).
1. In Netlify, click **Add new site → Import an existing project** and select your GitHub repository.
2. Configure build settings:
   - **Base directory:** `frontend`
   - **Build command:** `npm run build`
   - **Publish directory:** `dist`
3. Add **Environment variable** in Netlify:
   - `VITE_API_BASE_URL` = your Render backend URL (no trailing slash, e.g. `https://<your-render-service>.onrender.com`)
4. **NEVER** add `GEMINI_API_KEY` to Netlify environment variables.
5. Deploy the site, then copy the final Netlify URL back into Render's `ALLOWED_ORIGINS` and trigger a backend redeploy.

### 4. Post-Deployment Verification
1. Check backend health:
   ```bash
   curl https://<your-render-service>.onrender.com/api/health
   ```
   Confirm `"status": "ok"` and `"ai_configured": true`.
2. Verify live Gemini API communication from the backend (never exposes your key):
   ```bash
   curl -X POST https://<your-render-service>.onrender.com/api/ai/test
   ```
   Or open your deployed Netlify site → **Settings** → **Test Live Connection**.
3. Open browser DevTools on your Netlify site, paste sample Python code, click **Analyze Code**, and confirm:
   - Network requests go to your Render URL with no CORS errors.
   - No API keys appear anywhere in browser DevTools, JS bundles, or responses.

### Docker Compose (Self-Hosted with PostgreSQL)
```bash
set GEMINI_API_KEY=your_key_here
docker compose up --build
```

---

## Security & Privacy

- Submitted code is **never executed** on the server.
- Source code is **not persisted** in the database unless the user explicitly checks **Save source in DB**. Stored source code can be purged independently per record.
- Uploaded ZIP archives enforce size limits, entry limits, symlink rejection, and path traversal checks before cleaning up temp directories.
- GitHub URLs are strictly validated to `https://github.com/<owner>/<repo>` with no credentials, custom ports, or arbitrary hostnames.
- Global exception handling returns safe error messages without exposing stack traces or environment secrets.
- No finding is guaranteed to mean code is 100% secure; AI findings are labeled as potential issues requiring human review.

---

## Future Improvements

- Optional OAuth login and per-user workspaces for multi-tenant deployments
- Additional AI provider adapters (OpenAI, Anthropic, local Ollama) via `AIProvider`
- Language-native static analyzers for Go (`gosec`), Java (`spotbugs`), and C/C++ (`cppcheck`)
- Isolated container sandbox option for automated test verification of proposed fixes
