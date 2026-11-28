from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core import events
from app.models import Followup, Intervention, InterventionCatalog, Patient, utcnow
from app.services.audit import write_audit

STATUSES = ("suggested", "planned", "active", "completed", "cancelled")
REVIEW_OK = ("approved", "modified")


def review_gate_blocks(patient: Patient, new_status: str) -> bool:
    """High-risk patients cannot have interventions active/completed before clinician approval."""
    return (patient.current_tier == "High" and new_status in ("active", "completed")
            and patient.review_status not in REVIEW_OK)


def recommend(db: Session, patient: Patient, drivers: list[dict]) -> list[Intervention]:
    """Map risk drivers -> catalog interventions (rule-based, explainable)."""
    for old in repo.patient_interventions(db, patient.id):
        if old.status == "suggested":
            db.delete(old)
    db.flush()
    if patient.current_tier not in ("High", "Medium"):
        return []
    kept_types = {i.intervention_type for i in repo.patient_interventions(db, patient.id)
                  if i.status != "cancelled"}
    up = {d["feature"]: d for d in drivers if d["direction"] == "up"}
    best: dict[str, tuple[float, InterventionCatalog, str]] = {}
    for c in repo.list_catalog(db):
        if c.trigger_driver == "any":
            gain, why = c.expected_risk_reduction * 0.5, "Standard safety net for a patient flagged at elevated risk"
        elif c.trigger_driver in up:
            gain, why = c.expected_risk_reduction, f"Targets driver: {up[c.trigger_driver]['text']}"
        else:
            continue
        if c.intervention_type in kept_types:
            continue
        if c.intervention_type not in best or gain > best[c.intervention_type][0]:
            best[c.intervention_type] = (gain, c, why)
    created = []
    for gain, c, why in sorted(best.values(), key=lambda t: -t[0])[:5]:
        row = Intervention(
            patient_id=patient.id, catalog_id=c.id, intervention_type=c.intervention_type,
            resource=c.resource, description=c.description, rationale=why,
            expected_risk_reduction=c.expected_risk_reduction, owner_role=c.owner_role,
            effort_level=c.effort_level, cost=c.cost, status="suggested")
        db.add(row)
        created.append(row)
    return created


def ensure_followups(db: Session, patient: Patient) -> None:
    if patient.current_tier not in ("High", "Medium") or patient.followups:
        return
    base = patient.discharge_date
    plan = [("48-hour follow-up call", 2), ("7-day clinic / PCP visit check", 7), ("30-day outcome check", 30)]
    for kind, days in plan:
        db.add(Followup(patient_id=patient.id, kind=kind, due_date=base + timedelta(days=days),
                        status="pending", assignee_id=patient.assignee_id))


def update_status(db: Session, actor, intervention_id: int, status: str) -> Intervention:
    if status not in STATUSES:
        raise HTTPException(422, f"status must be one of {STATUSES}")
    row = db.get(Intervention, intervention_id)
    if not row:
        raise HTTPException(404, "Intervention not found")
    patient = db.get(Patient, row.patient_id)
    if review_gate_blocks(patient, status):
        raise HTTPException(409, "High-risk patient: clinician review must be approved before "
                                 "interventions can be marked active.")
    old = row.status
    row.status = status
    write_audit(db, actor.email, "INTERVENTION_STATUS", "intervention", row.id,
                {"patient_id": patient.id, "from": old, "to": status})
    db.commit()
    events.publish("intervention", patient_id=patient.id, status=status)
    return row


def add_from_catalog(db: Session, actor, patient: Patient, catalog_id: int, status: str = "planned") -> Intervention:
    c = db.get(InterventionCatalog, catalog_id)
    if not c:
        raise HTTPException(404, "Catalog entry not found")
    if review_gate_blocks(patient, status):
        raise HTTPException(409, "High-risk patient: clinician review required before activating.")
    row = Intervention(patient_id=patient.id, catalog_id=c.id, intervention_type=c.intervention_type,
                       resource=c.resource, description=c.description,
                       rationale=f"Added manually by {actor.name}", status=status,
                       expected_risk_reduction=c.expected_risk_reduction, owner_role=c.owner_role,
                       effort_level=c.effort_level, cost=c.cost)
    db.add(row)
    write_audit(db, actor.email, "INTERVENTION_ADD", "intervention", None,
                {"patient_id": patient.id, "type": c.intervention_type, "status": status})
    db.commit()
    return row


def serialize(i: Intervention) -> dict:
    return {"id": i.id, "patient_id": i.patient_id, "catalog_id": i.catalog_id, "type": i.intervention_type,
            "resource": i.resource, "description": i.description, "rationale": i.rationale,
            "expected_risk_reduction": i.expected_risk_reduction, "owner_role": i.owner_role,
            "effort": i.effort_level, "status": i.status, "updated_at": i.updated_at}
