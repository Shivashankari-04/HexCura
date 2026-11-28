# CareBridge - AI Hospital Readmission Risk & Care Coordination Assistant

Predicts each patient's 30-day readmission risk **before discharge**, explains the drivers, recommends targeted
interventions, helps coordinators prioritise and track them, and **requires clinician review of every High-risk flag**.

> AI-assisted decision support. **Not a diagnostic tool.** Clinicians make every decision.

## What's inside

| Layer | Tech |
|---|---|
| ML (`ml/`) | pandas, scikit-learn, XGBoost, SHAP. Logistic regression vs XGBoost, sigmoid-calibrated, per-patient SHAP top drivers in plain English, fairness audit, model card |
| Backend (`backend/`) | FastAPI, SQLAlchemy 2, Pydantic v2, JWT roles, SSE live updates, rate limiting. Layers: routers -> services -> repositories |
| Database | **Supabase (PostgreSQL)**. Relational tables (patients, encounters, risk_scores, interventions, followups, reviews, users, audit_log - hash-chained and immutable) plus a JSONB `documents` table (`backend/app/db/docstore.py`) for SHAP payloads, discharge packs, reminder logs, model versions and what-if runs |
| Security | Row Level Security is enabled on every table at startup, so Supabase's public Data API / anon key can read nothing; only the backend (table owner) can |
| Frontend (`frontend/`) | React + TypeScript + Vite + Tailwind + Recharts + TanStack Query (dark/light, Ctrl+K palette, skeletons, toasts, responsive) |
| Java (`reminder-service/`) | Spring Boot `POST /reminders/schedule`: SMS/WhatsApp previews in EN/HI/TE/TA. Optional: the backend falls back to a built-in generator if it is down |

### Innovations
1. **What-if simulator** - toggle interventions or edit inputs, see re-scored risk live.
2. **Capacity-aware optimizer** - greedy knapsack, "Today's best plan" under daily staff capacity.
3. **Risk-change alerts** - risk trend sparkline + early-warning flag after a lab/med update.
4. **Explainability trust layer** - confidence range, plain-English drivers, "why this intervention".
5. **Care Copilot** - grounded in stored data only, cites fields, optional LLM (never invents facts).
6. **Discharge pack** - 6th-grade wording in English/Hindi/Telugu/Tamil, QR code, print/PDF, read-aloud.
7. **Automated reminders** - previews logged to the document store, simulated send.
8. **Bed-capacity & ROI** - slider for prevented readmissions, bed-days, cost avoided, ROI per department.
9. **Equity view** - high-risk rate and intervention coverage by group, gaps flagged.
10. **Audit trail** - append-only hash chain, chain verification, CSV export.

**Business rule:** a High-risk patient's interventions cannot be marked *active/completed* until a clinician approves.
Enforced in `backend/app/services/interventions.py` and shown as a lock in the UI.

## Data flow

```mermaid
flowchart LR
    Ingest[Ingest CSV/JSON] --> Validate[Validate] --> DB[(Supabase Postgres)]
    DB --> Features[Feature build] --> Score[Calibrated model]
    Score --> SHAP[SHAP drivers] --> Docs[(JSONB documents)]
    Score --> Tier[Risk tier] --> Recommend[Recommend interventions]
    Recommend --> Worklist[Prioritised worklist]
    Worklist --> Gate{Clinician review gate}
    Gate -->|approved| Active[Active interventions]
    Active --> Followups[Follow-up tracking]
    Followups --> Analytics[Trends, capacity, equity]
    Gate --> Audit[(Audit log)]
```

## Set up Supabase (2 minutes)

1. Create a project at https://supabase.com and note the **database password** you choose.
2. Open **Project -> Connect** and copy the **Session pooler** connection string (the pooler works over IPv4 and from
   Render; the "direct" host is IPv6-only on the free tier).
3. Put it in `.env` as `DATABASE_URL=...` (replace `[YOUR-PASSWORD]`; URL-encode special characters, e.g. `@` -> `%40`).
   Tables are created automatically on first start. You do not need any Supabase API keys.

## Run locally (Python 3.11+; Node 20 only if you want the UI locally)

```bash
python run.py setup     # venv, dependencies, .env, dataset (UCI or synthetic fallback), trains the model
# edit .env and paste your Supabase DATABASE_URL
python run.py doctor    # verifies .env, database connection, model and data
python run.py seed      # ~2,000 scored patients, reviews, follow-ups (about a minute)
python run.py api       # API on :8000, docs at /docs
python run.py web       # UI on :5173 (needs Node.js)
python run.py verify    # end-to-end smoke test of the running API
python run.py test      # backend tests: need no database (they use in-memory SQLite)
```

`python run.py all` does setup, doctor, seed and starts the API. On Windows use `python` (or `py`) in PowerShell; no
`make` or IDE is required. Optional Java service: `cd reminder-service && mvn spring-boot:run`.
Optional containers instead of Supabase: `docker compose up --build` (local Postgres) then open http://localhost:8080.

Demo logins (password `demo1234`): `clinician@demo`, `coordinator@demo`, `admin@demo`.

## Host it

**Database:** your Supabase project (nothing else to host).

**Backend -> Render** (Blueprint from `render.yaml`, or Railway/Fly using `backend/Dockerfile` with the repo root as build
context; the image trains the model at build time). Environment variables:
`DATABASE_URL` (Supabase pooler string), `CORS_ORIGINS` and `PUBLIC_APP_URL` (your Vercel URL), `AUTO_SEED=true`
(seeds in the background on first boot when the database is empty), `SEED_PATIENTS=1200` for small instances,
`REMINDER_SERVICE_URL` (optional).

**Frontend -> Vercel** (connect the git repo): Root Directory `frontend`, Framework Vite, env var
`VITE_API_URL=https://<your-api>.onrender.com`. `frontend/vercel.json` already handles SPA routing.

Free tiers sleep when idle: open the app a few minutes before a demo. Rate limiting and live updates are per instance, so
run a single backend instance. Check `GET /health` (`database`, `documents`, `seed` status).

## 3-minute demo script

1. **Login** as `coordinator@demo`. Point out the AI-assisted banner and the live indicator.
2. **Dashboard** (20s): KPIs, department trend, tier donut, top drivers, **Today's best plan** (change capacity, re-optimise).
3. **Worklist** (30s): ranked by risk x urgency; driver chips, suggested interventions, early-warning icon. Open the top patient.
4. **Patient** (45s): gauge + confidence range, SHAP drivers in plain English, trend. In **What-if** tick two interventions and
   watch risk fall. In **Interventions** try *Mark active* -> blocked by the review gate. Ask the **Copilot** "What should I do first?".
5. **Clinician review** (30s): sign in as `clinician@demo`, show AI vs decision, reject without a comment (blocked), then approve.
   Back as coordinator, activate the intervention.
6. **Follow-ups** (20s): Kanban, overdue highlighting, log an outcome, **Remind** -> Hindi/Telugu/Tamil preview -> simulate send.
7. **Discharge pack** (15s): switch language, QR code, read aloud, print. Then **Capacity & ROI** slider, **Equity**, **Audit** (chain verified, CSV).

## Model & limitations
Metrics are written to `ml/artifacts/model_card.json` after training and shown on the **Model card** page
(AUROC, PR-AUC, Brier, calibration curve, per-group fairness). On the real UCI data expect AUROC around 0.62-0.68, typical
for this dataset; the synthetic fallback is easier and is labelled as such in the card.

Limitations: 1999-2008 US diabetic inpatients (may not generalise); probabilities are retrospectively calibrated, not
prospectively validated; intervention effects are catalogue estimates, not measured causal effects; demo patient names are
synthetic; the what-if and ROI numbers are planning aids.

## Ethics & safety
Decision support only. Every High-risk flag needs clinician review; rejections and modifications require a comment; all AI
flags and decisions are logged in a tamper-evident audit trail. Race is not a model input but is audited for equity. Logs contain
IDs only, never names or clinical values. The copilot and discharge text use only stored fields and never invent clinical facts.
Never commit `.env` or your database password.

## Screenshot checklist
Login - Dashboard - Worklist - Patient (drivers) - What-if - Review queue - Follow-up Kanban - Discharge pack (Hindi + QR) - Capacity & ROI - Equity - Audit - Model card.
