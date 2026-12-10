# FINDR AI — System Architecture

## 1. Architectural Overview

FINDR AI is a full-stack, multi-agent Lost & Found investigation platform built on a decoupled **React + TypeScript + Vite** frontend and a **Python 3.12 + FastAPI** backend, designed for **Google Cloud Run** deployment with **Gemini API**, **Firebase Authentication**, **Cloud Firestore**, and **Firebase Storage**.

When Google Cloud / Gemini credentials are not present in the environment, the backend runs in **Deterministic Demo / Local Persistence Mode** (SQLite + local signed-token auth + deterministic visual/semantic analyzers) so every workflow, agent execution, security boundary, and state transition executes real backend logic without fake logs or mocked UI responses.

## 2. Google Services Responsibility Matrix

| Google Service | Responsibility in FINDR AI | Fallback / Local Mode |
|---|---|---|
| **Google Gemini API** (`google-genai`) | Multimodal image attribute extraction, side-by-side visual comparison, semantic description normalization, ownership question phrasing, investigation summary | Deterministic image color/aspect/hash analyzer + TF-IDF/keyword semantic analyzer + structured question templates; explicitly flags `ai_mode: "deterministic_fallback"` when Gemini is unavailable |
| **Firebase Authentication** (`firebase-admin` + Web SDK) | User identity, email/password & token issuance, role claims (`student`, `admin`) | HMAC-SHA256 signed JWT tokens verified on every request with identical role-based middleware |
| **Cloud Firestore** | Persistent storage for `users`, `lost_reports`, `found_reports`, `investigations`, `agent_logs`, `verification_sessions`, `notifications`, `recovery_records`, `audit_logs`, `campus_locations` | SQLite (`findr_local.db`) via a unified `DatabaseService` repository interface |
| **Firebase Storage** | Secure storage of uploaded item images with content-type & size validation | Local `backend/uploads/` directory served through validated API endpoints |
| **Google Cloud Run** | Containerized production hosting (single-container FastAPI serving API + built Vite SPA, or split services) | Local `uvicorn` + `vite` dev/preview servers |

## 3. Repository Structure

```
d:\h2s-2\
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app, CORS, rate limiting, SSE, static SPA serving
│   │   ├── config.py                # Environment settings & Google service detection
│   │   ├── core/
│   │   │   ├── security.py          # Firebase token / JWT verification, RBAC, sanitization, prompt-injection guard
│   │   │   ├── rate_limit.py        # Sliding-window in-memory rate limiter
│   │   │   └── exceptions.py        # Structured HTTP exceptions
│   │   ├── models/
│   │   │   └── schemas.py           # Pydantic v2 request/response & agent I/O schemas
│   │   ├── services/
│   │   │   ├── database.py          # Unified repository (Firestore + SQLite fallback)
│   │   │   ├── storage.py           # Image validation, compression (Pillow), Firebase Storage / local store
│   │   │   ├── gemini_service.py    # Gemini multimodal + text client with caching, timeouts, retries
│   │   │   ├── matching_engine.py   # Hybrid weighted scoring (30/25/15/15/15) + explanations
│   │   │   └── verification.py      # Secret ownership Q&A, session expiry, attempt limits, replay protection
│   │   ├── agents/
│   │   │   ├── base.py              # BaseAgent contract (id, schema, status, timing, error handling)
│   │   │   ├── investigator.py      # Agent A: Report normalization & missing-detail detection
│   │   │   ├── visual.py            # Agent B: Image attribute extraction & visual comparison
│   │   │   ├── matching.py          # Agent C: Candidate search, hybrid scoring, ranking
│   │   │   ├── location.py          # Agent D: Campus zone & Haversine proximity analysis
│   │   │   ├── time_agent.py        # Agent E: Timestamp & reporting window analysis
│   │   │   ├── verification.py      # Agent F: Secure ownership question generation & validation
│   │   │   ├── notification.py      # Agent G: Personalized user notifications & tracking
│   │   │   ├── recovery.py          # Agent H: Handover coordination & state transitions
│   │   │   └── orchestrator.py      # Central DAG/concurrent orchestrator + SSE event bus
│   │   └── api/
│   │       ├── auth.py              # Register, login, profile
│   │       ├── reports.py           # Lost & found CRUD, image upload, pagination
│   │       ├── investigations.py    # Trigger investigation, SSE stream, visual comparison
│   │       ├── verification.py      # Start session, submit answers, status
│   │       ├── notifications.py     # User notifications & mark read
│   │       ├── recovery.py          # Handover scheduling, admin approval, completion
│   │       └── admin.py             # Admin dashboard stats, audit logs, suspicious activity, campus locations
│   ├── seed_demo.py                 # Realistic Scenario A/B/C seed data
│   ├── tests/                       # Comprehensive pytest suite
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                     # Typed API client & SSE hooks
│   │   ├── context/                 # AuthContext, NotificationContext
│   │   ├── components/              # Reusable UI, Modal, Badge, AgentTimeline, VisualComparisonCard
│   │   └── pages/                   # All 13 required pages
│   ├── package.json
│   └── vite.config.ts
├── Dockerfile                       # Multi-stage Cloud Run production build
├── firestore.rules                  # Strict Firestore security rules
├── storage.rules                    # Strict Firebase Storage rules
├── .env.example
├── README.md
├── PROMPTWARS_EVALUATION.md
├── architecture.md
├── implementation_plan.md
└── task_checklist.md
```

## 4. Multi-Agent Orchestration Flow

```mermaid
flowchart TD
    Req["Investigation Request (lost_id)"] --> Orch["Central Orchestrator"]
    Orch -->|"Step 1 (Concurrent)"| A["Agent A: Investigator"]
    Orch -->|"Step 1 (Concurrent)"| B["Agent B: Visual Intelligence"]
    A --> C["Agent C: Matching Agent"]
    B --> C
    C -->|"Step 2 (Concurrent per candidate)"| D["Agent D: Location Agent"]
    C -->|"Step 2 (Concurrent per candidate)"| E["Agent E: Time Agent"]
    D --> Rank["Hybrid Score Aggregation (30/25/15/15/15)"]
    E --> Rank
    Rank -->|"Candidates >= 55"| G["Agent G: Notification Agent"]
    Rank -->|"User claims"| F["Agent F: Verification Agent"]
    F -->|"Verified / Escalated"| H["Agent H: Recovery Agent"]
```

## 5. Controlled Recovery State Machine

```
REPORTED -> INVESTIGATING -> CANDIDATE_FOUND -> VERIFICATION_PENDING
  -> VERIFIED (or ESCALATED_TO_ADMIN) -> ADMIN_APPROVED -> HANDOVER_SCHEDULED -> RECOVERED -> ARCHIVED
```
No user can jump directly to `RECOVERED`. Only an `admin` role can transition to `ADMIN_APPROVED` and `RECOVERED` (confirming handover), and every transition is recorded in `audit_logs`.
