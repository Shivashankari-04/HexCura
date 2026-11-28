"""Analytics, copilot, discharge pack, audit, model card, admin, SSE."""
import asyncio
import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import schemas as s
from app.core import events
from app.core.config import get_settings
from app.core.security import current_user, current_user_query, require_roles
from app.db.sql import get_db
from app.models import AuditLog, Patient, User
from app.services import analytics as an, copilot, discharge, seed
from app.services.audit import verify_chain, write_audit
from app.services.i18n import LANGS
from ml.config import CARD_PATH

router = APIRouter()
STAFF = Depends(current_user)


@router.get("/analytics/kpis", tags=["analytics"])
def kpis(department: str | None = None, db: Session = Depends(get_db), user: User = STAFF):
    return an.kpis(db, department)


@router.get("/analytics/trends", tags=["analytics"])
def trends(months: int = Query(12, ge=1, le=36), db: Session = Depends(get_db), user: User = STAFF):
    return an.trends(db, months)


@router.get("/analytics/capacity", tags=["analytics"])
def capacity(effectiveness: float = Query(0.3, ge=0, le=1), department: str | None = None,
             db: Session = Depends(get_db), user: User = STAFF):
    return an.capacity(db, effectiveness, department)


@router.get("/analytics/equity", tags=["analytics"])
def equity(db: Session = Depends(get_db), user: User = STAFF):
    return an.equity(db)


@router.get("/analytics/drivers", tags=["analytics"])
def drivers(tier: str = "High", db: Session = Depends(get_db), user: User = STAFF):
    return an.drivers(db, tier)


@router.get("/departments", tags=["analytics"])
def departments(db: Session = Depends(get_db), user: User = STAFF):
    return sorted(set(db.scalars(select(Patient.department))))


@router.get("/model/card", tags=["model"])
def model_card(user: User = STAFF):
    if not CARD_PATH.exists():
        raise HTTPException(404, "Model not trained yet: run `python -m ml.train`")
    return json.loads(CARD_PATH.read_text())


@router.post("/copilot/chat", tags=["innovation"])
def chat(body: s.ChatIn, db: Session = Depends(get_db), user: User = STAFF):
    p = db.get(Patient, body.patient_id)
    if not p:
        raise HTTPException(404, "Patient not found")
    return copilot.answer(db, p, body.question)


@router.post("/patients/{patient_id}/discharge-summary", tags=["discharge"])
def discharge_summary(patient_id: int, body: s.DischargeIn, db: Session = Depends(get_db), user: User = STAFF):
    p = db.get(Patient, patient_id)
    if not p:
        raise HTTPException(404, "Patient not found")
    if p.current_tier == "High" and p.review_status == "pending":
        # still generated, but flagged so staff know the plan is not clinician-approved yet
        pack = discharge.generate(db, p, body.language)
        pack["warning"] = "Plan not yet clinician-approved; review before giving to the patient."
        return pack
    return discharge.generate(db, p, body.language)


@router.get("/languages", tags=["discharge"])
def languages():
    return LANGS


@router.get("/public/pack/{token}", tags=["public"])
def public_pack(token: str, lang: str | None = None):
    pack = discharge.public_pack(token, lang)
    if not pack:
        raise HTTPException(404, "Pack not found")
    return pack


@router.get("/audit", tags=["audit"])
def audit(limit: int = Query(200, le=1000), action: str | None = None, db: Session = Depends(get_db),
          user: User = STAFF):
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    rows = db.scalars(stmt).all()
    return {"chain_valid": verify_chain(db),
            "items": [{"id": r.id, "ts": r.ts, "actor": r.actor, "action": r.action, "entity": r.entity,
                       "entity_id": r.entity_id, "detail": r.detail, "hash": r.hash[:12]} for r in rows]}


@router.get("/audit/export", tags=["audit"])
def audit_export(db: Session = Depends(get_db), user: User = Depends(current_user_query)):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "timestamp", "actor", "action", "entity", "entity_id", "detail", "hash"])
    for r in db.scalars(select(AuditLog).order_by(AuditLog.id)):
        w.writerow([r.id, r.ts.isoformat(), r.actor, r.action, r.entity, r.entity_id,
                    json.dumps(r.detail, default=str), r.hash])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=carebridge_audit.csv"})


@router.post("/admin/reset-demo", tags=["admin"])
def reset_demo(db: Session = Depends(get_db), user: User = Depends(require_roles("admin"))):
    out = seed.seed_demo(db, get_settings().seed_patients)
    write_audit(db, user.email, "DEMO_RESET", "system", None, out)
    db.commit()
    return out


@router.get("/events", tags=["live"])
async def sse(user: User = Depends(current_user_query)):
    sub = events.subscribe()

    async def gen():
        try:
            yield "retry: 3000\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(sub[1].get(), timeout=20)
                    yield f"data: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            events.unsubscribe(sub)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
