import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.ratelimit import RateLimitMiddleware
from app.db import docstore
from app.db.sql import Base, SessionLocal, engine, harden_postgres
from app.models import Patient
from app.routers import core_routes, insight_routes
from app.services import seed

log = logging.getLogger("carebridge")
seed_state = {"status": "idle"}


def _auto_seed() -> None:
    """Seed demo data in the background so the API (and host health checks) come up immediately."""
    seed_state["status"] = "running"
    try:
        with SessionLocal() as db:
            seed.seed_demo(db, get_settings().seed_patients)
        seed_state["status"] = "done"
    except Exception as exc:  # noqa: BLE001
        log.exception("auto-seed failed")
        seed_state["status"] = f"failed: {type(exc).__name__}"


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    try:
        Base.metadata.create_all(engine)
        harden_postgres()
    except Exception as exc:
        log.error("Cannot reach the database. Check DATABASE_URL in .env (Supabase: use the pooler "
                  "connection string and URL-encode special characters in the password). %s", type(exc).__name__)
        raise
    with SessionLocal() as db:
        seed.seed_users(db)
        seed.seed_catalog(db)
        seed.register_model_version()
        empty = not db.scalar(select(Patient.id).limit(1))
    if get_settings().auto_seed and empty:
        log.info("AUTO_SEED enabled and database empty: seeding demo data in the background")
        threading.Thread(target=_auto_seed, daemon=True).start()
    else:
        # Always seed patient users even if patients already exist
        with SessionLocal() as db:
            seed.seed_patient_users(db)
    yield


app = FastAPI(
    title="CareBridge API", version="1.0.0", lifespan=lifespan,
    description="30-day readmission risk, explainable drivers and care coordination. "
                "AI-assisted: clinician review is required for every High-risk flag.")
app.add_middleware(RateLimitMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_list,
                   allow_origin_regex=get_settings().cors_origin_regex,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(core_routes.router)
app.include_router(insight_routes.router)


@app.exception_handler(PermissionError)
async def perm_handler(_: Request, exc: PermissionError):
    return JSONResponse({"detail": str(exc)}, status_code=403)


@app.get("/health", tags=["meta"])
def health():
    status = {"api": "ok"}
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        status["database"] = "ok"
    except Exception:  # noqa: BLE001
        status["database"] = "down"
    try:
        docstore.get_docs().ping()
        status["documents"] = "ok"
    except Exception:  # noqa: BLE001
        status["documents"] = "down"
    status["seed"] = seed_state["status"]
    return status
