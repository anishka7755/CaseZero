# CaseZero

**AI-powered cyber-noir murder mystery game — decrypt physical evidence, interrogate live suspects, and crack the case.**

[![CI](https://github.com/anishka7755/CaseZero/actions/workflows/ci.yml/badge.svg)](https://github.com/anishka7755/CaseZero/actions/workflows/ci.yml)

> **Live demo:** `YOUR-FRONTEND-URL`  
> *First load may take ~1 minute (free-tier cold start). Click **▶ ENTER AS GUEST** for instant zero-setup access.*

---

## Preview

![CaseZero Landing](docs/screenshots/01-landing.png)

| Dashboard | Case Briefing | Evidence Decryption |
| :---: | :---: | :---: |
| ![Dashboard](docs/screenshots/02-dashboard.png) | ![Briefing](docs/screenshots/03-briefing.png) | ![Evidence](docs/screenshots/04-evidence.png) |

| Live Interrogation | Case Resolution |
| :---: | :---: |
| ![Interrogation](docs/screenshots/05-interrogation.png) | ![Resolution](docs/screenshots/06-resolution.png) |

🎥 [Watch full guest walkthrough recording](docs/demo.mp4)

---

## What I Built

- **Structured AI Case Pipeline:** Gemini generates complete mysteries validated against strict Pydantic schemas (`CaseSchema`, `SuspectSchema`, `EvidenceSchema`), alongside 3 curated hand-tuned seed cases (Noir Detective, Cyberpunk, Gothic Manor).
- **Anti-Spoiler & Anti-Cheat Design:**
  - `is_guilty` is excluded from all public schemas (`SuspectPublic`) and never leaves the server.
  - Evidence `cipher_word` is never sent to the browser — clients receive a deterministic `scrambled_word` and verify guesses via `POST /ai/evidence/{id}/decrypt`.
  - Evidence `description` is gated server-side (`null` until the user has a `CaseProgress` row).
  - Truth reveal (`/ai/reveal-truth/{case_id}`) is gated behind solving the case or making at least 2 wrong accusations.
- **Instant Guest Demo Mode:** `POST /auth/demo` provisions an isolated `guest_<id>` session with a pre-filled detective profile, while 7-day-old guest rows are pruned automatically on startup.
- **Quota & Abuse Protection:** Per-user daily caps (`INTERROGATE_DAILY_LIMIT`, `ACCUSE_DAILY_LIMIT`) backed by SQLite `ai_usage` counters, a global daily circuit breaker (`GEMINI_DAILY_LIMIT`), `max_output_tokens` + 30s timeouts, graceful in-character interrogation fallbacks, and per-IP rate limiting on auth routes.
- **Admin-Only Generation:** `POST /ai/generate-case/` and `DELETE /ai/delete-case/{id}` are restricted to `ADMIN_USERNAMES` and explicitly block `guest_*` accounts.

---

## Architecture & Tech Stack

```mermaid
flowchart LR
  U[Browser / Next.js 16] -->|JWT + HTTPS| F[FastAPI Backend]
  F -->|SQLAlchemy| D[(SQLite / Postgres)]
  F -->|Seed on empty DB| S[seed_data/cases.json]
  F -->|Quota-checked + Grounded Prompts| G[Gemini API]
```

| Layer | Technology |
| :--- | :--- |
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4, Axios, Lucide Icons |
| Backend | FastAPI, Uvicorn, SQLAlchemy 2, Pydantic v2, Python-JOSE (JWT), Passlib + Bcrypt |
| AI | Google Gemini (`GEMINI_MODEL`, default `gemini-3.5-flash-lite`) |
| Database | SQLite (default, zero-config) / PostgreSQL via `DATABASE_URL` |
| CI / Deploy | GitHub Actions, Render (`render.yaml`), Vercel |

---

## Challenges & What I Learned

1. **Preventing spoiler leakage via ORM serialization:** Returning SQLAlchemy models directly risked exposing `is_guilty` and `cipher_word`. Switching to explicit Pydantic public schemas (`SuspectPublic`, `EvidencePublic`) built per-user stopped both spoiler and answer leaks.
2. **Fixing LLM narrative drift:** Early `/ai/accuse/` prompts only passed the suspect's name and `YES/NO`, causing Gemini to invent unrelated victims and detectives. Grounding the prompt in the case title, backstory, suspect alibi/description, evidence names, and player detective name kept verdicts consistent.
3. **Surviving ephemeral free-tier storage:** Free hosting wipes local SQLite on redeploy. Adding idempotent startup seeding from `fastapi/api/seed_data/cases.json` lets the app self-heal immediately on boot.
4. **Controlling LLM cost on a public demo:** Exposing AI endpoints without authentication or caps can drain API quota quickly. Combining JWT-required guest sessions, DB-backed per-user daily limits, a global daily circuit breaker, token caps, and graceful fallbacks protects the key while keeping the demo smooth.

---

## Local Setup (PowerShell)

### 1. Backend
```powershell
cd fastapi
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example api\.env
# Fill in AUTH_SECRET_KEY, GEMINI_API_KEY in api\.env
cd api
uvicorn main:app --reload
```

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) and click **▶ ENTER AS GUEST**.

### Environment Variables

| Variable | Where | Default | Description |
| :--- | :--- | :--- | :--- |
| `AUTH_SECRET_KEY` | Backend | *(required)* | Hex secret for signing JWTs |
| `AUTH_ALGORITHM` | Backend | `HS256` | JWT signing algorithm |
| `GEMINI_API_KEY` | Backend | *(required)* | Google Gemini API key (no billing needed for free tier) |
| `GEMINI_MODEL` | Backend | `gemini-3.5-flash-lite` | Gemini model ID |
| `DATABASE_URL` | Backend | `sqlite:///./case0_app.db` | SQLAlchemy connection string |
| `FRONTEND_ORIGINS` | Backend | `http://localhost:3000` | Comma-separated CORS origins |
| `ADMIN_USERNAMES` | Backend | `""` | Comma-separated admin usernames |
| `UNSPLASH_ACCESS_KEY` | Backend | `""` | Optional cover image fetching for generated cases |
| `INTERROGATE_DAILY_LIMIT` | Backend | `30` | Max interrogations per user per UTC day |
| `ACCUSE_DAILY_LIMIT` | Backend | `5` | Max accusations per user per UTC day |
| `GEMINI_DAILY_LIMIT` | Backend | `400` | Global daily Gemini call circuit breaker |
| `NEXT_PUBLIC_API_URL` | Frontend | `http://127.0.0.1:8000` | Backend API base URL |
| `NEXT_PUBLIC_SITE_URL` | Frontend | `http://localhost:3000` | Canonical site URL for OG metadata |

---

## Roadmap

- Global detective leaderboard
- Streaming suspect interrogation replies (SSE)
- Managed PostgreSQL persistence for production deployments
- Automated pytest + Playwright end-to-end test suite
- Further modularization of `frontend/src/app/page.tsx` subcomponents

---

Built by **Anishka Verma** ([@anishka7755](https://github.com/anishka7755)) · Licensed under the [MIT License](LICENSE).
