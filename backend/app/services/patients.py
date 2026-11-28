import io
import random
from datetime import timedelta

import pandas as pd
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.models import AuditLog, Encounter, Patient, Review, User, utcnow
from app.schemas import PatientIn
from app.services import interventions as iv
from app.services import scoring
from app.services.audit import write_audit
from ml.features import diag_group

FIRST = ["Asha", "Ravi", "Meena", "Arjun", "Priya", "Kiran", "Sunita", "Vikram", "Lakshmi", "Rahul",
         "Anita", "Suresh", "Deepa", "Manoj", "Kavita", "Imran", "Fatima", "Joseph", "Maria", "Nikhil"]
LAST = ["Sharma", "Reddy", "Iyer", "Nair", "Patel", "Khan", "Das", "Rao", "Menon", "Singh",
        "Gupta", "Pillar", "Verma", "Naidu", "Joshi", "Thomas", "Bose", "Kulkarni", "Shetty", "Mehta"]
UCI_TO_APP = {"A1Cresult": "a1c_result", "change": "med_change", "diabetesMed": "diabetes_med"}


def random_name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def next_mrn(db: Session) -> str:
    n = (db.scalar(select(Patient.id).order_by(Patient.id.desc()).limit(1)) or 0) + 1
    return f"MRN{100000 + n}"


def create_patient(db: Session, actor: User | None, data: PatientIn, score: bool = True) -> Patient:
    d = data.model_dump()
    days = d.pop("days_until_discharge")
    now = utcnow()
    mrn = d.pop("mrn") or next_mrn(db)
    name = d.pop("name") or random_name(random.Random(mrn))
    if db.scalar(select(Patient.id).where(Patient.mrn == mrn)):
        raise HTTPException(409, f"MRN {mrn} already exists")
    dis = now + timedelta(days=days)
    p = Patient(mrn=mrn, name=name, admit_date=dis - timedelta(days=d["time_in_hospital"]),
                discharge_date=dis, discharged=days < 0, **d)
    db.add(p)
    db.flush()
    db.add(Encounter(patient_id=p.id, department=p.department, admit_date=p.admit_date,
                     discharge_date=p.discharge_date, los=p.time_in_hospital,
                     diag_group=diag_group(p.diag_1), readmitted_30d=None))
    write_audit(db, actor.email if actor else "system", "PATIENT_INGEST", "patient", p.id, {"mrn": mrn})
    if score:
        scoring.score_and_save(db, p, trigger="initial", actor=actor.email if actor else "system")
    else:
        db.commit()
    return p


def ingest_csv(db: Session, actor: User, content: bytes, limit: int = 500) -> dict:
    try:
        df = pd.read_csv(io.BytesIO(content), na_values="?").head(limit)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, f"Could not parse CSV: {type(exc).__name__}") from None
    df = df.rename(columns=UCI_TO_APP)
    created, errors = 0, []
    fields = set(PatientIn.model_fields)
    for idx, row in df.iterrows():
        rec = {k: (None if pd.isna(v) else v) for k, v in row.items() if k in fields}
        rec = {k: (v.item() if hasattr(v, "item") else v) for k, v in rec.items() if v is not None}
        try:
            create_patient(db, actor, PatientIn(**rec))
            created += 1
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            errors.append({"row": int(idx) + 2, "error": str(getattr(exc, "detail", exc))[:120]})
    return {"created": created, "failed": len(errors), "errors": errors[:20]}


def serialize(p: Patient, full: bool = False) -> dict:
    base = {"id": p.id, "mrn": p.mrn, "name": p.name, "age": p.age, "gender": p.gender, "race": p.race,
            "department": p.department, "language": p.language, "score": p.current_score,
            "tier": p.current_tier, "ci_low": p.current_ci_low, "ci_high": p.current_ci_high,
            "review_status": p.review_status, "early_warning": p.early_warning,
            "discharged": p.discharged, "discharge_date": p.discharge_date, "admit_date": p.admit_date,
            "assignee_id": p.assignee_id, "readmitted_30d": p.readmitted_30d}
    if full:
        base["clinical"] = {c: getattr(p, c) for c in scoring.RAW_COLUMNS if c not in ("age", "race", "gender")}
    return base


def detail(db: Session, p: Patient) -> dict:
    out = serialize(p, full=True)
    hist = repo.score_history(db, p.id)
    out["history"] = [{"id": h.id, "score": h.score, "tier": h.tier, "trigger": h.trigger,
                       "created_at": h.created_at} for h in hist]
    out["drivers"] = p.current_drivers or []
    out["model_version"] = hist[-1].model_version if hist else None
    out["interventions"] = [iv.serialize(i) for i in repo.patient_interventions(db, p.id)]
    timeline = [{"ts": p.admit_date, "kind": "admit", "text": f"Admitted to {p.department}"}]
    timeline += [{"ts": h.created_at, "kind": "score",
                  "text": f"Risk scored {round(h.score * 100)}% ({h.tier}) - {h.trigger.replace('_', ' ')}"}
                 for h in hist]
    for a in db.scalars(select(AuditLog).where(AuditLog.entity == "patient", AuditLog.entity_id == p.id)):
        if a.action not in ("PATIENT_INGEST",):
            timeline.append({"ts": a.ts, "kind": "audit", "text": a.action.replace("_", " ").title()})
    for r, name in db.execute(select(Review, User.name).join(User, User.id == Review.reviewer_id)
                              .where(Review.patient_id == p.id)).all():
        timeline.append({"ts": r.created_at, "kind": "review",
                         "text": f"Clinician {name}: {r.decision}" + (f" - {r.comment}" if r.comment else "")})
    timeline.append({"ts": p.discharge_date, "kind": "discharge",
                     "text": "Discharged" if p.discharged else "Planned discharge"})
    out["timeline"] = sorted(timeline, key=lambda t: t["ts"])
    return out


def list_patients(db: Session, q: str | None, department: str | None, tier: str | None,
                  limit: int, offset: int) -> dict:
    stmt = select(Patient)
    if q:
        stmt = stmt.where(Patient.name.ilike(f"%{q}%") | Patient.mrn.ilike(f"%{q}%"))
    if department:
        stmt = stmt.where(Patient.department == department)
    if tier:
        stmt = stmt.where(Patient.current_tier == tier)
    from sqlalchemy import func
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Patient.current_score.desc().nulls_last()).limit(limit).offset(offset)).all()
    return {"total": total, "items": [serialize(p) for p in rows]}
