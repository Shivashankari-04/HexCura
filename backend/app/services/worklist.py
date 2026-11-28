from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.models import Followup, Patient, utcnow


def urgency(days_to_discharge: int, discharged: bool) -> float:
    """Pre-discharge: closer discharge = more urgent. Post-discharge: urgency fades over 30 days."""
    if not discharged:
        return 1.0 + 1.5 / (1 + max(days_to_discharge, 0))
    since = max(-days_to_discharge, 0)
    return 1.0 + 0.5 * max(0.0, 1 - since / 30)


def priority(score: float, days_to_discharge: int, discharged: bool) -> float:
    return round(score * urgency(days_to_discharge, discharged), 4)


def days_to_discharge(p: Patient, now=None) -> int:
    now = now or utcnow()
    return (p.discharge_date.date() - now.date()).days


def worklist(db: Session, tiers=("High", "Medium"), department=None, review_status=None,
             assignee_id=None, include_closed=False, q=None, limit=200, offset=0) -> dict:
    now = utcnow()
    stmt = select(Patient).where(Patient.current_tier.in_(tiers))
    if not include_closed:
        stmt = stmt.where(Patient.discharge_date >= now - timedelta(days=30))
    if department:
        stmt = stmt.where(Patient.department == department)
    if review_status:
        stmt = stmt.where(Patient.review_status == review_status)
    if assignee_id:
        stmt = stmt.where(Patient.assignee_id == assignee_id)
    if q:
        stmt = stmt.where(Patient.name.ilike(f"%{q}%") | Patient.mrn.ilike(f"%{q}%"))
    patients = list(db.scalars(stmt))
    ivs = repo.interventions_for(db, [p.id for p in patients])
    next_due = dict(db.execute(
        select(Followup.patient_id, func.min(Followup.due_date))
        .where(Followup.status.in_(("pending", "contacted", "escalated")))
        .group_by(Followup.patient_id)).all())
    items = []
    for p in patients:
        d = days_to_discharge(p, now)
        items.append({
            "id": p.id, "mrn": p.mrn, "name": p.name, "age": p.age, "gender": p.gender,
            "department": p.department, "score": p.current_score, "tier": p.current_tier,
            "ci_low": p.current_ci_low, "ci_high": p.current_ci_high,
            "drivers": (p.current_drivers or [])[:3], "review_status": p.review_status,
            "early_warning": p.early_warning, "discharged": p.discharged,
            "discharge_date": p.discharge_date, "days_to_discharge": d,
            "priority": priority(p.current_score or 0, d, p.discharged),
            "assignee_id": p.assignee_id, "next_followup_due": next_due.get(p.id),
            "interventions": [{"id": i.id, "type": i.intervention_type, "status": i.status,
                               "resource": i.resource} for i in ivs.get(p.id, [])][:4],
        })
    items.sort(key=lambda x: -x["priority"])
    return {"total": len(items), "items": items[offset:offset + limit]}
