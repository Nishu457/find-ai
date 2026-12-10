# FINDR AI — The Lost & Found Detective

**Tagline:** *Lost Something? Let AI Find It.*

FINDR AI is a production-engineered, multi-agent Lost & Found investigation platform built for **PromptWars AI**.

---

## 1. Chosen Vertical & Problem Statement

**Challenge Vertical:** **The Lost & Found Detective** (*Campus Life | Automation | Image Intelligence | Multi-Agent Collaboration*)

Educational institutions, public spaces, and large events maintain lost and found reports in disconnected silos, making manual matching slow, inaccurate, and vulnerable to fraudulent claims. FINDR AI unifies reporting, multimodal image intelligence, spatiotemporal matching, private ownership verification, and administrator-controlled recovery into one autonomous system.

---

## 2. Approach, Logic & How the Solution Works

### Hybrid Matching Engine (`backend/app/services/matching_engine.py`)
- `Final Score = (Visual × 0.30) + (Description × 0.25) + (Category × 0.15) + (Location × 0.15) + (Time × 0.15)`
- Sub-scores are normalized to `0–100` with transparent explanations.
- Conflicting distinctive cues (e.g., a lost black wallet *with* a silver chain vs. a found plain black wallet) lower confidence and display explicit conflict evidence.
- Ranking tiers (`backend/app/core/constants.py`): `90–100` Very strong candidate, `75–89` Strong candidate, `55–74` Possible candidate, `< 55` Low relevance.

### 8-Agent Collaborative Workflow (`backend/app/agents/`)
1. **Reporting & Ingestion (`api/reports.py`):** Users sign in (email/password or Google Identity Services) and submit lost/found reports with compressed JPEG uploads (`storage.py`). Found-item reporters attach `private_evidence` clues stripped from all public `ReportPublic` responses. Submitting a found item autonomously triggers reverse-matching on open same-category lost reports.
2. **Central Orchestration (`agents/orchestrator.py`):**
   - **Investigator Agent (`investigator.py`)** + **Visual Intelligence Agent (`visual.py`)** execute concurrently (`asyncio.gather`) to normalize descriptions and extract attributes via Gemini (`gemini-3.5-flash-lite`) or deterministic fallback (`visual_analyzer.py`), cached by image SHA-256 hash.
   - **Matching Agent (`matching.py`)**, **Location Agent (`location.py`)**, and **Time Agent (`time_agent.py`)** evaluate candidates concurrently using Haversine proximity and chronological checks.
   - **Verification Agent (`verification.py`)** and **Notification Agent (`notification.py`)** assess readiness and notify matched users, streaming real execution logs via short-lived SSE tickets (`POST /api/auth/sse-ticket`).
3. **Secret Ownership Verification (`services/verification.py`):** Claimants answer private clue questions within a `20`-minute, `3`-attempt window (`409` replay protection).
4. **Admin Approval & Handover (`agents/recovery.py`, `api/recovery.py`):** Admins review candidates and audit trails, approve handover (generating a `6`-character `handover_code`), and confirm pickup at the security desk to mark the item `RECOVERED`.

---

## 3. Architecture & Google Cloud Services

| Google Service | Responsibility | Fallback Mode |
|---|---|---|
| **Google Gemini API** (`google-genai`) | Multimodal attribute extraction, side-by-side comparison, verification question phrasing | Deterministic Pillow + keyword analyzer (`ai_mode: "deterministic_fallback"`) |
| **Firebase Authentication & Google OAuth** | Firebase ID token verification & Google Sign-In (`POST /api/auth/google`) | Signed HS256 JWTs + `bcrypt` |
| **Cloud Firestore** (`firestore_store.py`) | Persistent collections (`users`, `reports`, `investigations`, `verification_sessions`, `notifications`, `recovery_records`, `audit_logs`, `campus_locations`, `image_cache`, `image_blobs`) | SQLite (`sqlite_store.py`) |
| **Firebase Storage** (`storage.py`) | Compressed item image storage | Firestore `image_blobs` + local disk |
| **Google Cloud Run / Docker** (`Dockerfile`) | Single-container hosting serving FastAPI APIs and built React SPA | Local `uvicorn` + `vite` |

### Assumptions Made
- When `GEMINI_API_KEY` is unavailable or fails, FINDR AI falls back deterministically without fabricating AI logs.
- Self-registered accounts default to `student`; `admin` accounts are provisioned via `ADMIN_EMAIL` / `ADMIN_PASSWORD` environment variables.

---

## 4. Folder Structure

```text
├── backend/
│   ├── app/
│   │   ├── agents/          # BaseAgent + Agents A-H + InvestigationOrchestrator
│   │   ├── api/             # FastAPI routers (auth, reports, investigations, verification, notifications, recovery, admin)
│   │   ├── core/            # constants.py, exceptions.py, rate_limit.py, security.py
│   │   ├── models/          # Pydantic v2 schemas (schemas.py)
│   │   ├── services/        # database.py, firestore_store.py, sqlite_store.py, db_schema.py, storage.py, gemini_service.py, visual_analyzer.py, matching_engine.py, verification.py
│   │   ├── bootstrap.py     # Idempotent campus location & env admin bootstrap
│   │   ├── config.py        # Typed Pydantic settings
│   │   ├── dependencies.py  # Cached FastAPI dependency providers
│   │   └── main.py          # FastAPI entrypoint, central error handlers, SPA routing
│   ├── tests/               # pytest suite (test_findr.py)
│   ├── pyproject.toml       # Ruff lint & format rules
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/             # Typed fetch client & error helpers (client.ts)
│   │   ├── components/      # Reusable UI & domain components
│   │   ├── constants/       # Shared frontend constants
│   │   ├── context/         # AuthContext & NotificationContext
│   │   ├── pages/           # All 13 application pages
│   │   └── types/           # TypeScript domain interfaces
│   ├── eslint.config.js     # ESLint + TypeScript + React Hooks rules
│   └── package.json
├── Dockerfile
├── firestore.rules
├── storage.rules
└── .env.example
```

---

## 5. Setup, Linting & Test Commands

### Setup
1. Copy `.env.example` to `.env` and configure `GEMINI_API_KEY`, `FINDR_JWT_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `GOOGLE_OAUTH_CLIENT_ID`, and optional Firebase credentials.
2. **Backend:**
   ```powershell
   cd backend
   python -m venv venv
   .\venv\Scripts\pip.exe install -r requirements.txt
   .\venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
   ```
3. **Frontend (dev mode):**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

### Linting & Tests
```powershell
# Backend lint & tests
cd backend
.\venv\Scripts\ruff.exe check app tests
.\venv\Scripts\pytest.exe -v

# Frontend lint, unit tests & production build
cd frontend
npm run lint
npm test
npm run build
```
