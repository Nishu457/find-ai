# FINDR AI — PromptWars Evaluation Audit

This document summarizes FINDR AI's architecture, security controls, efficiency optimizations, accessibility features, and executed verification results across all official evaluation parameters.

---

## 1. Code Quality

- **Modular Backend (`backend/app/`)**: Cleanly separated into `core/` (`security.py`, `rate_limit.py`, `exceptions.py`), `models/` (`schemas.py`), `services/` (`database.py`, `firestore_store.py`, `sqlite_store.py`, `db_schema.py`, `storage.py`, `gemini_service.py`, `visual_analyzer.py`, `matching_engine.py`, `verification.py`), `agents/` (`base.py`, `investigator.py`, `visual.py`, `matching.py`, `location.py`, `time_agent.py`, `verification.py`, `notification.py`, `recovery.py`, `orchestrator.py`), `bootstrap.py`, and typed domain routers (`api/`).
- **Modular Frontend (`frontend/src/`)**: Strict TypeScript (`strict: true`, `noUnusedLocals`, `noUnusedParameters`), typed API client (`api/client.ts`), shared types (`types/index.ts`), reusable components (`Navbar.tsx`, `StatusBadge.tsx`, `AlertBanner.tsx`, `AgentTimeline.tsx`, `VisualComparisonCard.tsx`, `GoogleSignInButton.tsx`, `RecoveryQueuePanel.tsx`, `AdminAuditLocationsPanel.tsx`), and 13 responsive pages.
- **Verification**: `tsc -b && vite build` compiles with 0 errors and 0 chunk warnings; `pytest` passes 15/15 tests and `vitest` passes 6/6 tests.

---

## 2. Security

- **Authentication & OAuth**: Verifies Firebase ID tokens (`firebase_admin.auth.verify_id_token`), Google Identity Services OAuth tokens (`google.oauth2.id_token.verify_oauth2_token`), and server-signed HS256 JWTs (`bcrypt` password hashing); issues short-lived (`60s`) SSE tickets (`POST /api/auth/sse-ticket`) so full JWTs never appear in EventSource URLs.
- **Authorization & Private Evidence Isolation**: Server-side RBAC (`require_admin`), participant checks on investigation & SSE stream endpoints, and strict `ReportPublic` response projections that strip `private_evidence` from all public/student APIs.
- **Verification & Recovery Guards**: Enforces 3-attempt limits, 20-minute session expiry, replay protection (`409 Conflict`), controlled recovery state transitions (`VERIFIED` → `ADMIN_APPROVED` → `RECOVERED`), and 6-character `handover_code` pickup validation.
- **Input & Upload Protection**: Sliding-window rate limiting, HTML escaping (`sanitize_text`), prompt-injection filtering (`guard_prompt_injection`), JPEG/PNG/WebP MIME & `<= 5 MB` upload limits, path traversal protection, and strict `firestore.rules` + `storage.rules`.

---

## 3. Efficiency

- **Image Compression & Caching**: Resizes uploaded images to max `1280px` JPEG (and `< 700 KB` for Firestore `image_blobs` persistence), checks `image_cache` by SHA-256 hash before calling Gemini, and applies `15s` timeouts with `2` bounded retries.
- **Concurrency & Bundle Splitting**: `InvestigationOrchestrator` executes independent agents concurrently (`asyncio.gather`), endpoints support `limit`/`offset` pagination and filtering, and Vite splits `vendor` and `charts` chunks cleanly.

---

## 4. Testing

- **Backend (`pytest -v`)**: **15 / 15 passed** (`backend/tests/test_findr.py`), covering matching math, location/time scoring, prompt-injection guards, RBAC boundaries, upload validation, private evidence isolation, Scenarios A/B/C/D, expired/failed verification sessions, Google OAuth verification, handover pickup codes, SSE tickets, and agent failure containment.
- **Frontend (`npm test` / Vitest)**: **6 / 6 passed** (`frontend/src/App.test.tsx`).
- **Production Build (`npm run build`)**: `tsc -b && vite build` passed with exit code 0.

---

## 5. Accessibility

- Semantic `<header>`, `<nav aria-label>`, `<main>`, `<section>`, `<article>`, and `<ol aria-label>` landmarks with keyboard `"Skip to main content"` link and explicit `<h1>`–`<h3>` heading hierarchy on every page.
- Explicit `<label htmlFor>` bindings, `aria-busy`, `aria-invalid`, `aria-describedby`, `role="alert"`, `aria-live="polite"`, WCAG AA+ contrast (`#FFFFFF` / `#94a3b8` on `#0B0F14` and `#0B0F14` on `#D4F53C`), and `@media (prefers-reduced-motion: reduce)` support.

---

## 6. Problem Statement Alignment

- Delivers the complete autonomous Lost & Found Detective journey: Lost/Found Submission → Image Compression & Multimodal Visual Analysis → Hybrid 30/25/15/15/15 Matching & Autonomous Reverse-Matching → Spatiotemporal Scoring → Secret Ownership Verification → User Notifications → Admin Handover Approval & Pickup Code Confirmation → `RECOVERED` Archive.

---

## 7. Effective Google Services Usage

- **Google Gemini API (`google-genai`, `gemini-3.5-flash-lite`)**: Multimodal image attribute extraction, side-by-side comparison, and verification question phrasing (with deterministic fallback when unavailable).
- **Cloud Firestore & Firebase Auth / Storage**: Persistent `FirestoreStore` collections + `image_blobs`, Firebase ID token verification, and `firestore.rules` / `storage.rules`.
- **Google Identity Services (OAuth 2.0)**: `Continue with Google` account creation and sign-in.
- **Google Cloud Run**: Multi-stage `Dockerfile` serving FastAPI APIs and the built React SPA on `$PORT`.
