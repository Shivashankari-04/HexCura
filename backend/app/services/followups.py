from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import events
from app.models import Followup, Patient, User, utcnow
from app.services.audit import write_audit

STATUSES = ("pending", "contacted", "completed", "missed", "escalated")


def serialize(f: Followup, p: Patient) -> dict:
    overdue = f.status in ("pending", "contacted", "escalated") and f.due_date < utcnow()
    return {"id": f.id, "patient_id": p.id, "mrn": p.mrn, "name": p.name, "department": p.department,
            "tier": p.current_tier, "kind": f.kind, "due_date": f.due_date, "status": f.status,
            "overdue": overdue, "outcome_notes": f.outcome_notes, "readmitted_flag": f.readmitted_flag,
            "assignee_id": f.assignee_id, "language": p.language}


def list_followups(db: Session, status: str | None = None, overdue: bool = False,
                   patient_id: int | None = None, limit: int = 500) -> list[dict]:
    stmt = select(Followup, Patient).join(Patient, Patient.id == Followup.patient_id)
    if status:
        stmt = stmt.where(Followup.status == status)
    if patient_id:
        stmt = stmt.where(Followup.patient_id == patient_id)
    if overdue:
        stmt = stmt.where(Followup.status.in_(("pending", "contacted", "escalated")),
                          Followup.due_date < utcnow())
    stmt = stmt.order_by(Followup.due_date).limit(limit)
    return [serialize(f, p) for f, p in db.execute(stmt).all()]


def update(db: Session, user: User, followup_id: int, status: str | None, outcome_notes: str | None,
           readmitted_flag: bool | None, assignee_id: int | None) -> dict:
    f = db.get(Followup, followup_id)
    if not f:
        raise HTTPException(404, "Follow-up not found")
    if status is not None:
        if status not in STATUSES:
            raise HTTPException(422, f"status must be one of {STATUSES}")
        if status in ("completed", "escalated", "missed") and not (outcome_notes or f.outcome_notes):
            raise HTTPException(422, "An outcome note is required to close, miss or escalate a follow-up")
        f.status = status
    if outcome_notes is not None:
        f.outcome_notes = outcome_notes
    if assignee_id is not None:
        f.assignee_id = assignee_id
    p = db.get(Patient, f.patient_id)
    if readmitted_flag is not None:
        f.readmitted_flag = readmitted_flag
        p.readmitted_30d = True if readmitted_flag else p.readmitted_30d
    write_audit(db, user.email, "FOLLOWUP_UPDATE", "followup", f.id,
                {"patient_id": f.patient_id, "status": f.status, "readmitted": f.readmitted_flag})
    db.commit()
    events.publish("followup", id=f.id, status=f.status)
    return serialize(f, p)
