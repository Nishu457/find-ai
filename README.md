# FINDR AI — The Lost & Found Detective

**Tagline:** *Lost Something? Let AI Find It.*

FINDR AI is a production-engineered, multi-agent Lost & Found investigation platform built for **PromptWars AI**.

---

## 1. Chosen Vertical

**Challenge Vertical:** **The Lost & Found Detective** (*Campus Life | Automation | Image Intelligence | Multi-Agent Collaboration*)

Educational institutions, public spaces, and large events maintain lost and found reports in disconnected silos, making manual matching slow and error-prone. FINDR AI unifies reporting, visual forensics, spatiotemporal matching, private ownership verification, and administrator-controlled recovery into one autonomous system.

---

## 2. Approach and Logic

FINDR AI combines **multimodal AI reasoning** with **deterministic scoring and security boundaries** so the system never hallucinates matches or exposes private ownership clues:

1. **Hybrid Weighted Matching Engine (`backend/app/services/matching_engine.py`):**
   - `Final Score = (Visual × 0.30) + (Description × 0.25) + (Category × 0.15) + (Location × 0.15) + (Time × 0.15)`
   - All sub-scores are normalized to `0–100` with explicit explanations.
   - Missing or conflicting evidence (e.g., a lost black wallet *with* a silver chain vs. a found plain black wallet) reduces confidence and flags conflicts instead of auto-matching.
   - Classifications: `90–100` (Very strong candidate), `75–89` (Strong candidate), `55–74` (Possible candidate), `< 55` (Low relevance).
2. **8-Agent Collaborative Architecture (`backend/app/agents/`):**
   - **Agent A — Investigator:** Normalizes lost reports and detects missing details.
   - **Agent B — Visual Intelligence:** Extracts structured visual attributes (`primary_color`, `secondary_color`, `brand`, `visible_features`, `distinctive_marks`, `uncertain_attributes`) and performs side-by-side comparison.
   - **Agent C — Matching:** Evaluates active found reports and pairs visual + semantic similarity.
   - **Agent D — Location:** Computes Haversine coordinate distance and campus zone relevance.
   - **Agent E — Time:** Evaluates chronological plausibility and reporting window proximity.
   - **Agent F — Verification:** Generates ownership questions from private finder clues without exposing expected answers.
   - **Agent G — Notification:** Dispatches personalized match, approval, and recovery alerts.
   - **Agent H — Recovery:** Enforces controlled, admin-only state transitions (`VERIFIED`/`ESCALATED_TO_ADMIN` → `ADMIN_APPROVED` → `RECOVERED`).
   - Independent agents execute concurrently via `asyncio.gather`, streaming real backend events via Server-Sent Events (SSE).

---

## 3. How the Solution Works (End-to-End Flow)

1. **Lost / Found Reporting:** Users register or sign in (`POST /api/auth/register`, `/api/auth/login`), upload compressed item photos (`POST /api/reports/upload-image`), and submit reports. Found-item reporters attach private identifying clues (`private_evidence`) that are stripped from all public API projections (`ReportPublic`).
2. **Autonomous Multi-Agent Investigation:** Submitting a lost item triggers `InvestigationOrchestrator.run_investigation`, running Agents A–G and recording real `AgentExecutionLog` timelines and candidate rankings.
3. **Visual Comparison Room:** Users inspect lost and found items side by side with separated *Matching*, *Conflicting*, and *Uncertain* visual cues.
4. **Secret Ownership Verification:** Claimants start a time-bounded (`20 min`), attempt-limited (`max 3`) verification session (`POST /api/verification/start`). Deterministic backend matching evaluates answers, blocks replay attacks (`409`), and escalates uncertain cases to admins.
5. **Admin Approval & Recovery Handover:** Campus admins review candidates, audit logs, and verification results, approve the handover desk (`POST /api/recovery/{id}/admin-decision`), and confirm handover (`POST /api/recovery/{id}/confirm-handover`), notifying both parties and marking the item `RECOVERED`.

---

## 4. Assumptions Made

- **Graceful AI / Storage Fallback:** When `GEMINI_API_KEY` is unavailable or quota-limited, the platform automatically switches to `deterministic_fallback` (Pillow color/quality analysis + structured keyword/token scoring) with transparent status reporting and zero fake AI logs.
- **Database & Storage Portability:** Cloud Firestore is used in production (`FIREBASE_PROJECT_ID` + service account); SQLite (`findr_local.db`) serves as the local fallback. Compressed JPEG images (`<= 5 MB`, max `1280px`) are stored in Firebase Storage when configured or local disk otherwise.
- **Role-Based Security:** Newly registered accounts default to `student`; `admin` accounts are provisioned via environment configuration (`ADMIN_EMAIL`, `ADMIN_PASSWORD`) or Firebase custom claims, and only admins can approve or finalize item handovers.

---

## Architecture & Google Cloud Integration

| Google Service | Responsibility | Local / Fallback Mode |
|---|---|---|
| **Google Gemini API** (`google-genai`) | Multimodal visual attribute extraction, side-by-side comparison, verification question phrasing | Deterministic Pillow + structured attribute & keyword analyzer (`ai_mode: "deterministic_fallback"`) |
| **Firebase Authentication** | User identity verification & custom role claims (`student`, `admin`) | Signed HS256 JWT tokens verified server-side |
| **Cloud Firestore** | Persistent collections (`users`, `reports`, `investigations`, `verification_sessions`, `notifications`, `recovery_records`, `audit_logs`, `campus_locations`, `image_cache`) | SQLite (`backend/findr_local.db`) via unified `DatabaseService` |
| **Firebase Storage** | Validated & compressed item image storage | Local `backend/uploads/` served via `/api/reports/images/{id}` |
| **Google Cloud Run** | Single-container production hosting (`Dockerfile` serving FastAPI + built React SPA) | Local `uvicorn` + `vite` |

See [architecture.md](architecture.md) and [PROMPTWARS_EVALUATION.md](PROMPTWARS_EVALUATION.md) for full details.

---

## Quick Start & Tests

1. Copy `.env.example` to `.env` and configure `GEMINI_API_KEY`, `FINDR_JWT_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and optional Firebase credentials.
2. **Backend:** `cd backend && .\venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000`
3. **Frontend:** `cd frontend && npm run dev`
4. **Backend Tests (13 tests):** `cd backend && .\venv\Scripts\pytest.exe -v`
5. **Frontend Tests & Build (5 tests):** `cd frontend && npm test && npm run build`

---

## Deployment (Google Cloud Run)

```bash
firebase deploy --only firestore:rules,storage
gcloud builds submit --tag gcr.io/<PROJECT_ID>/findr-ai
gcloud run deploy findr-ai \
  --image gcr.io/<PROJECT_ID>/findr-ai \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars FINDR_ENV=production,FIREBASE_PROJECT_ID=<PROJECT_ID>,GEMINI_MODEL=gemini-3.5-flash-lite \
  --set-secrets GEMINI_API_KEY=GEMINI_API_KEY:latest,FINDR_JWT_SECRET=FINDR_JWT_SECRET:latest,FIREBASE_SERVICE_ACCOUNT_JSON=FIREBASE_SERVICE_ACCOUNT_JSON:latest
```
