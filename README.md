# DRAIN-EYE

Citizens photograph clogged drains; AI rates the blockage and waste type; the DLH
(Dinas Lingkungan Hidup) dashboard shows reports, a map, risk per area, alerts and a
maintenance queue. Built for a Government Information Systems course project, on top
of an original version by a colleague (used with permission, credited in the
presentation).

| Part | Tech | Folder |
|------|------|--------|
| Web app / PWA (UI in Bahasa Indonesia) | React 19 + Vite, Leaflet, Recharts | `frontend/` |
| API | FastAPI (Python 3.12) | `backend/` |
| Login & roles (`warga`, `dlh_operator`, `dlh_manager`) | Supabase Auth + `profiles` table | Supabase project |
| Image AI | Two ONNX classifiers: severity (`clear / partial / blocked / severely_blocked`), waste (`organic / plastic / debris`) | `model/severity`, `model/waste` |
| Flood risk (original) | LSTM trained on synthetic data (being replaced, see "Status") | `model/lstm` |

## Prerequisites (Windows)

- Python 3.12 (`py -3.12 --version`)
- Node.js 20 LTS or newer (`node --version`), from https://nodejs.org
- Git
- A Supabase project of your own (free tier is fine)

## 1. Backend (FastAPI)

```powershell
cd backend
copy .env.example .env
py -3.12 -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

`backend/.env` settings (see `backend/.env.example`):

| Variable | Meaning |
|----------|---------|
| `ALLOWED_ORIGINS` | Frontend addresses allowed to call the API, comma-separated. Default `http://localhost:5173`. Add your deployed frontend URL here. |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | Used from fix #1/#2 (login check, database). The service role key is secret: backend only. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Used from fix #7 (photo check). |

Run the commands from inside `backend/`: the API stores uploads in `backend/uploads/`
and, in the original version, reports in `backend/detections.json` (both git-ignored).

Check it works: open http://127.0.0.1:8000/health (should say `healthy`) and the
interactive API docs at http://127.0.0.1:8000/docs.

The ONNX models are loaded from `model/` at startup; the console prints
`Severity classifier (ONNX) loaded` and `Waste classifier (ONNX) loaded`.
If they are missing the API falls back to random "simulation" results.

## 2. Frontend (React + Vite)

```powershell
cd frontend
copy .env.example .env
npm install
npm run dev
```

Then open http://localhost:5173.

Edit `frontend/.env` so the app talks to your own services (all three are required;
if one is missing the app shows a "Konfigurasi belum lengkap" page instead of
silently using someone else's backend):

| Variable | Meaning |
|----------|---------|
| `VITE_API_URL` | Backend URL, e.g. `http://127.0.0.1:8000` for local development |
| `VITE_SUPABASE_URL` | Supabase > Project Settings > API > Project URL |
| `VITE_SUPABASE_ANON_KEY` | Supabase anon / publishable key (meant for browsers; never put the service role key here) |

Vite reads `.env` only at startup: restart `npm run dev` after editing it. When you
deploy (e.g. Vercel), set the same variables in the host's environment settings
and redeploy.

`.env` files are git-ignored; only the `.env.example` templates are committed.
Never commit keys or tokens.

## 3. Supabase

The frontend expects a `profiles` table with one row per user:

| Column | Type | Notes |
|--------|------|-------|
| `id` | `uuid` (= `auth.users.id`) | primary key |
| `full_name` | `text` | from sign-up form |
| `role` | `text` | `warga` (default), `dlh_operator` or `dlh_manager` |

New sign-ups are citizens (`warga`). Give DLH staff their role by editing the row in
the Supabase table editor. A SQL setup script (tables, row-level security, sign-up
trigger) will be added with fixes #1 and #2.

## Project layout

```
backend/app/main.py              FastAPI app, CORS, routers
backend/app/api/                 routes: detection, dashboard, risk
backend/app/services/            severity + waste classifiers, risk scoring
backend/app/utils/               image preprocessing
frontend/src/pages/              Upload (warga), History, Dashboard, Peta, Alert, Analitik, Laporan
frontend/public/data/            Jakarta boundary GeoJSON for the map
model/                           ONNX models and training scripts
```

## Status

The original code is in the first git commit. Known issues being fixed (see the
commit history for progress): no authentication on the report API, reports stored
in a JSON file, photo GPS metadata kept, random values in risk scores, LSTM on
synthetic data, only 10 hard-coded areas, any image accepted as a drain, colleague's
backend/Supabase hard-coded, empty placeholder files.
