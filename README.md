# CodeTest (formerly PyRun)

CodeTest is a proctored Python coding test platform migrated to **React.js + Vite**, **Python FastAPI**, **PostgreSQL** (with **SQLAlchemy** & **Alembic**), **Firebase Authentication**, and **Judge0** sandboxed code execution.

---

## 1. Architecture Overview

```
pyrun-compiler-main/
├── backend/
│   ├── alembic/                  # Alembic database migrations
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py           # Firebase Bearer token verification & IP extraction
│   │   │   └── routes/           # health, auth, sessions, execute endpoints
│   │   ├── core/                 # Config, SQLAlchemy engine, Firebase Admin, exceptions
│   │   ├── models/               # User, UserProfile, CodingSession, Cooldown, ExecutionHistory
│   │   ├── schemas/              # Pydantic request/response schemas
│   │   ├── services/             # Auth sync, cooldown enforcement, sessions, Judge0 client
│   │   └── main.py               # FastAPI app entrypoint
│   ├── tests/                    # Pytest automated test suite
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── .env.example
│   └── serviceAccountKey.json.example
├── frontend/
│   ├── src/
│   │   ├── components/           # CodeEditor, OutputConsole, Navbar, LandingCard, PasswordInput
│   │   ├── config/               # Firebase Web SDK initialization
│   │   ├── context/              # AuthContext (Email/Password + Google Sign-In)
│   │   ├── pages/                # LoginPage, SignupPage, DashboardPage
│   │   ├── services/             # API client attaching Firebase ID token
│   │   ├── test/                 # Vitest + React Testing Library tests
│   │   └── utils/                # Form validation & password strength helpers
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js
└── README.md
```

---

## 2. Features Preserved & Upgraded

- **Authentication**: Firebase Email/Password login & registration, Google Sign-In, password visibility toggles, and live password strength meter.
- **PostgreSQL + Alembic**: Replaces Firestore with relational tables (`users`, `user_profiles`, `coding_sessions`, `cooldowns`, `execution_history`). Firebase UID remains the canonical user identity; backend automatically creates/updates PostgreSQL user records upon token verification.
- **Judge0 Code Execution**: Replaces local `subprocess`/PTY execution. Submits Python code to Judge0 through FastAPI, polls for completion, and returns `stdout`, `stderr`, `compile_output`, execution status, runtime, and memory usage.
  - **Important Limitation**: Standard Judge0 execution is **non-interactive** (unlike a live PTY). CodeTest provides a **Standard Input (`stdin`)** box in the console panel so users can enter all `input()` lines before clicking **Run**.
- **Proctored Coding Workspace**:
  - Line-numbered Python editor with synchronized scroll, auto-indentation on `Enter` (including extra indent after `:`), `Tab` = 4 spaces, and `Ctrl+Enter` / `Cmd+Enter` to run.
  - Fullscreen session enforcement, **10-minute cooldown** enforced server-side in PostgreSQL at both **account-level** and **IP-level**.
  - Best-effort browser monitoring: blocks copy/paste/cut/right-click/drag-drop and DevTools/reload shortcuts, and ends the session with cooldown on fullscreen exit, tab switch, or window blur. *(Note: Browser-side monitoring is best-effort deterrence, not guaranteed security.)*
- **Teacher & Student Assessment System**:
  - **Student Portal** (`/login`, `/signup`, `/student/dashboard`, `/student/assessments/:id`, `/assessments/:id/leaderboard`, plus `/dashboard` standalone Python sandbox): Join published assessments with an **8-digit code**, solve questions one at a time with auto-save, run Python + `stdin` via Judge0, submit for automated hidden test-case evaluation, view live countdown & violation warnings, and inspect leaderboards.
  - **Teacher Portal** (`/teacher/login`, `/teacher/signup`, `/teacher/dashboard`, `/teacher/assessments/:id/edit`, `/teacher/assessments/:id/analytics`, `/teacher/assessments/:id/students/:participantId`): Create assessments, type questions or extract drafts from **text-based PDFs** (`pypdf`), reorder/edit/delete questions, publish to generate a unique **8-digit access code**, close/reopen assessments, and inspect analytics, leaderboards, and individual student code + violation logs.

---

## 3. Environment Configuration Guide

### Backend (`backend/.env`)
Copy `backend/.env.example` to `backend/.env`:

```powershell
Copy-Item backend\.env.example backend\.env
```

Configure:
- `DATABASE_URL`: PostgreSQL connection string, e.g. `postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/kodetest`
- `CORS_ORIGINS`: Comma-separated allowed frontend URLs (default: `http://localhost:5173,http://127.0.0.1:5173`)
- `TEACHER_INVITE_CODE`: Optional invite code required when registering a Teacher account at `/teacher/signup` (leave blank for open local dev signup).
- **Firebase Admin SDK** (choose one):
  - Place your downloaded `serviceAccountKey.json` at `backend/serviceAccountKey.json` (`FIREBASE_SERVICE_ACCOUNT_PATH=serviceAccountKey.json`), **OR**
  - Paste the JSON string into `FIREBASE_SERVICE_ACCOUNT`.
- **Judge0 API**:
  - For official public Judge0 CE (development):
    - `JUDGE0_API_URL=https://ce.judge0.com`
    - Leave `JUDGE0_API_KEY` and `JUDGE0_API_HOST` blank.
  - For RapidAPI Judge0 CE:
    - `JUDGE0_API_URL=https://judge0-ce.p.rapidapi.com`
    - `JUDGE0_API_KEY=<your-rapidapi-key>`
    - `JUDGE0_API_HOST=judge0-ce.p.rapidapi.com`

### Frontend (`frontend/.env`)
Copy `frontend/.env.example` to `frontend/.env`:

```powershell
Copy-Item frontend\.env.example frontend\.env
```

Fill in your Firebase Web App config (`VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, `VITE_FIREBASE_APP_ID`).

---

## 4. Windows Setup & Startup Commands

### Prerequisites
- Python 3.11+
- Node.js 20+ & npm
- PostgreSQL 15+ (running locally or remotely)

### Step 1: Database Setup & Migrations
Create the PostgreSQL database `kodetest`, then run Alembic migrations:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
```

### Step 2: Start the FastAPI Backend
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
API docs will be available at `http://localhost:8000/api/docs`.

### Step 3: Start the React Frontend
Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

### Production Build (Frontend)
```powershell
cd frontend
npm run build
```

---

## 5. Running Automated Tests

### Backend Tests (Pytest)
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest -v
```

### Frontend Tests (Vitest)
```powershell
cd frontend
npm test
```
