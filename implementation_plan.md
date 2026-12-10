# FINDR AI — Implementation Plan

## Phase 1: Workspace Inspection & Planning
- Verified Node v24.11.0, npm 11.6.1, Python 3.12.9 (`C:\Users\nishu\AppData\Local\Programs\Python\Python312\python.exe`).
- Identified missing external credentials (`GEMINI_API_KEY`, Firebase service account) -> designed clean adapter layer supporting live Google Cloud/Gemini/Firebase when configured and deterministic local mode otherwise.
- Technical risks & mitigations:
  - *Risk*: Gemini API latency or quota failure. *Mitigation*: Image SHA-256 analysis caching, 15s timeout, bounded 2 retries, graceful deterministic fallback, no fake logs.
  - *Risk*: Prompt injection in user descriptions or private evidence. *Mitigation*: Input sanitization, delimited data blocks in Gemini prompts, deterministic backend verification scoring.
  - *Risk*: Private found-item evidence leaking in public APIs or agent logs. *Mitigation*: Strict Pydantic response projection stripping `private_evidence` from all public/student endpoints and excluding secrets from `agent_logs`.

## Phase 2: Backend Core & Database Layer
1. Create `backend/venv` using Python 3.12.9 and install `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `python-multipart`, `pillow`, `pyjwt`, `passlib[bcrypt]`/`bcrypt`, `google-genai`, `firebase-admin`, `pytest`, `httpx`.
2. Implement `config.py`, `core/security.py` (Firebase token verification + local JWT, RBAC, prompt-injection & HTML sanitization), `core/rate_limit.py`.
3. Implement `services/database.py` with full Firestore + SQLite parity for all collections, pagination, and audit logging.
4. Implement `services/storage.py` (MIME/size validation, Pillow image compression & perceptual/color fingerprint extraction).

## Phase 3: AI Services, Multi-Agent Engine & Matching
1. Implement `services/gemini_service.py` (multimodal attribute extraction, side-by-side comparison, semantic description analysis, question generation) with SHA-256 caching and graceful fallback.
2. Implement `services/matching_engine.py` with exact configurable weights (`0.30, 0.25, 0.15, 0.15, 0.15`), explicit handling of unknown/conflicting evidence, and score explanations.
3. Implement Agents A–H (`investigator`, `visual`, `matching`, `location`, `time_agent`, `verification`, `notification`, `recovery`) and `orchestrator.py` with `asyncio.gather` concurrency, real timestamps, error handling, retry support, and SSE event streaming.
4. Implement all FastAPI routers (`auth`, `reports`, `investigations`, `verification`, `notifications`, `recovery`, `admin`) and `seed_demo.py` covering Scenarios A, B, C, and D.

## Phase 4: Frontend (React + TypeScript + Tailwind + Vite)
1. Scaffold Vite React-TS project in `frontend/`, install `tailwindcss`, `lucide-react`, `react-router-dom`, `recharts`.
2. Build Dark Navy / Charcoal / Electric Blue / Purple Accent design system with accessible focus rings, ARIA labels, semantic HTML, and responsive navigation.
3. Build all 13 pages:
   1. Landing page (`/`)
   2. Login & Registration (`/auth`)
   3. Student Dashboard (`/dashboard`)
   4. Report Lost Item (`/report/lost`)
   5. Report Found Item (`/report/found`)
   6. AI Match Discovery (`/matches`)
   7. Visual Comparison Room (`/compare/:investigationId/:candidateId`)
   8. AI Investigation Room (`/investigations/:id`)
   9. Ownership Verification (`/verify/:investigationId/:candidateId`)
   10. Notifications (`/notifications`)
   11. Recovery Center (`/recovery`)
   12. Admin Dashboard (`/admin`)
   13. Investigation Detail Page (`/admin/investigations/:id`)

## Phase 5: Testing, Browser Verification & Audit
1. Write and run comprehensive `pytest` suite covering matching, visual extraction, verification security boundaries, RBAC, rate limiting, agent failures, orchestration, recovery state machine, and end-to-end scenarios A–D.
2. Build frontend (`npm run build`) and run Vitest component/interaction tests.
3. Start live backend + frontend, test end-to-end in browser via browser subagent, fix any console/API errors.
4. Write `PROMPTWARS_EVALUATION.md`, `Dockerfile`, `firestore.rules`, `storage.rules`, and `README.md`.
