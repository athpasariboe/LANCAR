# LANCAR — Lapor Saluran & Drainase Warga

Citizens photograph clogged drains; AI rates the blockage and waste type; the DLH
(Dinas Lingkungan Hidup) dashboard shows reports, a map, risk per area, alerts and a
maintenance queue. Built for a Government Information Systems course project, on top
of an original version called DRAIN-EYE by a colleague (used with permission,
credited in the presentation). It is a prototype, not an official DLH system.

| Part | Tech | Folder |
|------|------|--------|
| Web app / PWA (UI in Bahasa Indonesia) | React 19 + Vite, Leaflet, Recharts | `frontend/` |
| API | FastAPI (Python 3.12) | `backend/` |
| Login & roles (`warga`, `dlh_operator`, `dlh_manager`) | Supabase Auth + `profiles` table | Supabase project |
| Image AI | Two ONNX classifiers: severity (`clear / partial / blocked / severely_blocked`), waste (`organic / plastic / debris`) | `model/severity`, `model/waste` |
| Priority & risk score | Fixed, explainable formula (no AI, no randomness) | `backend/app/services/priority.py` |

**Design rule:** the AI only describes the photo (severity class, waste type).
Priority and risk scores come from a fixed formula that anyone can recompute by hand.

## Prerequisites (Windows)

- Python 3.12 (`py -3.12 --version`)
- Node.js 20 LTS or newer (`node --version`), from https://nodejs.org
- Git
- A Supabase project of your own (free tier is fine)

## 1. Supabase (login, database, photo storage)

1. Create a project at https://supabase.com (free tier, region Southeast Asia/Singapore).
2. Open **SQL Editor > New query** and run each file in [`supabase/`](supabase/) in
   order (paste the whole file, click **Run**). They are safe to run again.
   [`001_init.sql`](supabase/001_init.sql) creates:
   - `profiles`: one row per user with their `role` (`warga`, `dlh_operator`,
     `dlh_manager`). A trigger adds the row on sign-up, always as `warga`.
   - `reports`: one row per citizen photo. **No e-mail is stored**, only the user id.
   - `report-photos`: a private storage bucket (JPEG/PNG, max 5 MB).
   - Row Level Security: browsers can only read their own profile row. Reports and
     photos are reachable only through the backend, which checks the login token
     and role on every request. Nobody can change their own role.

   [`002_location_source.sql`](supabase/002_location_source.sql) adds
   `reports.location_source` (see "Photo privacy and location" below).
   [`003_kelurahan_kode.sql`](supabase/003_kelurahan_kode.sql) adds
   `reports.kelurahan_kode` (see "Kelurahan list" below).
3. Optional for testing: **Authentication > Sign In / Providers > Email**, turn off
   **Confirm email** so test accounts can log in without clicking an e-mail link.
4. Copy the keys (Project Settings > API Keys) into the `.env` files below.

**Making a DLH account:** register normally in the app, then run in the SQL Editor
(edit the e-mail):

```sql
update public.profiles set role = 'dlh_manager'   -- or 'dlh_operator'
where id = (select id from auth.users where email = 'staff@example.com');
```

The user must log out and in again (the backend remembers roles for up to 60 s).

### Who can do what

| Action | warga | dlh_operator / dlh_manager |
|--------|:-----:|:--------------------------:|
| Upload a photo | ✅ | ✅ |
| See own reports | ✅ | ✅ (`?mine=true`) |
| See all reports, dashboard, map, risk, statistics | ❌ | ✅ |
| Mark a report as handled | ❌ | ✅ |

Every API call except `/` and `/health` needs `Authorization: Bearer <Supabase
access token>`; the frontend adds it automatically. Without it the API answers 401.

### Photo privacy and location

Phone photos carry EXIF metadata: the GPS position where the photo was taken, the
time, the camera make/model. On upload the backend
(`backend/app/utils/photo_privacy.py`):

1. reads the GPS position from the photo, then
2. keeps only the pixels: rotated upright, at most 2048 px, re-saved as JPEG with
   no EXIF, XMP, colour profile or comments. Only this clean copy is analysed and
   stored; the original file is discarded.

The report location is chosen in this order and recorded in `location_source`:

| `location_source` | Meaning |
|-------------------|---------|
| `gps` | the citizen pressed "Gunakan Lokasi Saya" (browser/phone GPS) |
| `photo` | no browser GPS; position read from the photo, only if it is inside DKI Jakarta |
| `default` | no position available; the point (Monas) is only an approximation |

Photos uploaded before this existed can be cleaned with
`venv\Scripts\python.exe scripts\strip_stored_photo_metadata.py` (from `backend/`).

### Kelurahan list

All 267 kelurahan of DKI Jakarta (44 kecamatan, 6 kota/kabupaten) from the official
region codes, **Kepmendagri No 300.2.2-2138 Tahun 2025**, as published in
[github.com/cahyadsn/wilayah](https://github.com/cahyadsn/wilayah) (MIT licence).

- [`data/wilayah/dki_kelurahan.json`](data/wilayah/dki_kelurahan.json) is the
  single list used by the backend and, through `GET /api/wilayah/kelurahan`
  (public, no login), by the upload page.
- Rebuild it with `backend\venv\Scripts\python.exe data\scripts\build_kelurahan.py`
  (from the project root). The source is pinned to one commit, so the output is
  always the same; the script stops if the source no longer names that Kepmendagri
  or if a kelurahan has no parent kecamatan/kota.
- Reports store the code (`kelurahan_kode`, e.g. `31.72.01.1005` = Pluit). The
  backend rejects unknown codes and takes the kelurahan and kecamatan names from
  the list, so names are always spelled the official way.

### Priority and risk score (fixed formula)

```
Case priority  = severity weight × confirmation factor × flood-prone factor
  severity weight     (from the AI) clear 0 · partial 1 · blocked 2 · severely blocked 3
  confirmation factor 1 + log2(number of reports of the same case)   (1 until duplicate merging exists)
  flood-prone factor  1.5 if the kelurahan is in data/wilayah/rawan_banjir.json, else 1.0

Kelurahan score = min(100, 10 × sum of priorities of cases not yet handled)
  low < 25 · moderate 25–49 · high 50–74 · critical ≥ 75
  no reports at all -> "belum ada data" (no number is invented)
```

Examples: one "blocked" report in Tebet Barat = 20 (low); one "severely blocked"
in Pluit (flood-prone) = 10 × 3 × 1.5 = 45 (moderate); plus a "blocked" in Pluit =
10 × (4.5 + 3) = 75 (critical). Every score in the API and on the dashboard comes
with its calculation, e.g. `10 × (3×1×1.5 + 2×1×1.5) = 75`. Each report's own label
is its severity class translated directly (clear → low … severely blocked → critical).

**Flood-prone list** ([`data/wilayah/rawan_banjir.json`](data/wilayah/rawan_banjir.json),
34 kelurahan, each with official code, category and source):

- 25 *rawan banjir* kelurahan mapped by BPBD DKI Jakarta on the basis of Pergub DKI
  No 13/2021 (flood contingency plan), as reported by Detik (8 Nov 2023, BPBD Pusdatin)
  and Kompas (27 Oct 2022, Head of BPBD). Reason given: repeated flooding, close to
  the Ciliwung and Pesanggrahan rivers.
- 10 *rawan rob* (tidal flood) kelurahan named repeatedly in BPBD early warnings
  (Dec 2025, Nov 2026). Pluit is in both lists. "Muara Angke" in the warnings is an
  area inside Kel. Pluit, not a kelurahan; Kepulauan Seribu is only told to "stay
  alert" without named kelurahan, so it is not included.

The backend refuses to start if a code in this file is not in the official
kelurahan list. The LSTM of the original version (trained on a formula with
synthetic data, needed TensorFlow) and its random fallback values were removed;
the backend now starts in about 1 s instead of about 10 s.

The original version had 10 hard-coded names. "Mampang" and "Tebet" are not
kelurahan (the official ones are Mampang Prapatan, Tebet Barat and Tebet Timur),
and six others are shared with a kecamatan name. Codes avoid that ambiguity.

## 2. Backend (FastAPI)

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
| `SUPABASE_URL` | Supabase Project URL (`https://<ref>.supabase.co`; a trailing `/rest/v1/` is ignored) |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase **secret** key (`sb_secret_...`) or legacy `service_role` key. Bypasses Row Level Security: backend only, never in the frontend or in git. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Used from fix #7 (photo check). |

Reports are stored in the Supabase `reports` table and photos in the
`report-photos` bucket, so nothing is lost when the backend is redeployed.

Check it works: open http://127.0.0.1:8000/health (should say `healthy`) and the
interactive API docs at http://127.0.0.1:8000/docs.

The ONNX models are loaded from `model/` at startup; the console prints
`Severity classifier (ONNX) loaded` and `Waste classifier (ONNX) loaded`.
There are no random fallbacks: without the severity model, uploads are refused
with an error; without the waste model, the waste type is left empty.

## 3. Frontend (React + Vite)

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

The installed app (PWA) caches pages and scripts for offline use, but never API
responses: they contain logged-in data and would stay on a shared phone after logout.

## Project layout

```
supabase/001_init.sql            database tables, storage bucket, access rules
backend/app/main.py              FastAPI app, CORS, routers
backend/app/auth.py              login token + role check for every request
backend/app/api/                 routes: detection, dashboard, risk
backend/app/services/            Supabase data access, severity + waste classifiers, risk scoring
backend/app/utils/               image preprocessing
frontend/src/config.js           settings from frontend/.env
frontend/src/utils/apiClient.js  API client that adds the login token
frontend/src/pages/              Upload (warga), History, Dashboard, Peta, Alert, Analitik, Laporan
frontend/public/data/            Jakarta boundary GeoJSON for the map
model/                           ONNX models and training scripts
```

## Status

The original code is in the first git commit; see the commit history for each fix.

Done: settings in `.env` (fix 8); reports in the Supabase database (fix 2); login
and role checked by the backend, no e-mails stored or shown (fix 1); photo
metadata removed, photo GPS used only as a fallback location (fix 3); official
list of all 267 kelurahan (fix 6); fixed priority formula instead of random values
and the LSTM, "belum ada data" for kelurahan without reports, no invented numbers on
the dashboard (fixes 4 and 5).

Still to fix: any image accepted as a drain (7), empty placeholder files (9).
