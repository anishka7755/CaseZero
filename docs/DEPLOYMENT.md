# CaseZero Deployment Guide (Render + Vercel)

This guide deploys the FastAPI backend on **Render** (free tier) and the Next.js frontend on **Vercel** (free tier).

---

## 1. Backend on Render

1. Create a **New Web Service** on [Render](https://render.com) connected to `anishka7755/CaseZero`.
2. Render will auto-detect `render.yaml` at the repo root, or configure manually:
   - **Root Directory:** `fastapi/api`
   - **Build Command:** `pip install -r ../requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/health`
   - **Plan:** Free
3. Add the environment variables in Render Dashboard → **Environment**:
   - `AUTH_SECRET_KEY`: generate with `python -c "import secrets; print(secrets.token_hex(32))"`
   - `AUTH_ALGORITHM`: `HS256`
   - `GEMINI_API_KEY`: use a Gemini API key **without billing attached** (free tier) so quota caps can never incur charges
   - `GEMINI_MODEL`: `gemini-3.5-flash-lite`
   - `DATABASE_URL`: `sqlite:///./case0_app.db`
   - `FRONTEND_ORIGINS`: `http://localhost:3000` *(temporarily — you will update this after deploying Vercel)*
   - `ADMIN_USERNAMES`: your chosen admin username
   - `UNSPLASH_ACCESS_KEY`: optional (leave blank if unused)
   - `INTERROGATE_DAILY_LIMIT`: `30`
   - `ACCUSE_DAILY_LIMIT`: `5`
   - `GEMINI_DAILY_LIMIT`: `400`
4. Deploy and wait for `/health` to return `{"status":"ok"}`. Note your Render URL (e.g., `https://casezero-api.onrender.com`).

> **Note on SQLite & Free Tier:** Render's free filesystem is ephemeral—SQLite resets on redeploy/spin-down, and `main.py` automatically re-seeds the 3 demo cases from `seed_data/cases.json` on startup.

---

## 2. Frontend on Vercel

1. Import `anishka7755/CaseZero` in [Vercel](https://vercel.com).
2. Set **Root Directory** to `frontend`.
3. Framework Preset: **Next.js** (auto-detected).
4. Add Environment Variables:
   - `NEXT_PUBLIC_API_URL`: your Render backend URL (e.g., `https://casezero-api.onrender.com`) — **no trailing slash**.
   - `NEXT_PUBLIC_SITE_URL`: your Vercel production URL (e.g., `https://casezero.vercel.app`).
5. Click **Deploy**. Note your live Vercel URL.

---

## 3. Connect CORS (Important!)

1. Go back to **Render Dashboard → Environment**.
2. Update `FRONTEND_ORIGINS` to your exact Vercel URL (e.g., `https://casezero.vercel.app`, or comma-separated if you also want `http://localhost:3000`).
3. Save changes (Render will redeploy in ~30 seconds).
4. Update the `Live demo:` link in `README.md` to your Vercel URL.

---

## 4. Keeping the Backend Warm for Interviews

Render free tier spins down after 15 minutes of inactivity (causing a ~45–60s cold start, handled by the frontend's cold-start banner). To avoid any wait during a live demo:
- Open `https://<your-render-url>/health` 2 minutes before an interview, **or**
- Set up a free uptime monitor (e.g., UptimeRobot / cron-job.org) to ping `GET /health` every 10–14 minutes.

---

## 5. Post-Deploy Test Checklist

- [ ] `GET https://<render-url>/health` returns `{"status":"ok"}`.
- [ ] Open Vercel URL → landing page loads with OG metadata and no console errors.
- [ ] Click **▶ ENTER AS GUEST** → lands directly on dashboard with 3 seeded cases.
- [ ] How-to-Play overlay appears on first visit and stays dismissed on reload.
- [ ] Open a case → decrypt an evidence item with a wrong guess (rejected) and right guess (unlocked).
- [ ] Interrogate a suspect → receives an in-character reply.
- [ ] Make an accusation → receives grounded Resolution Report.
