from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core import events
from app.models import Intervention, InterventionCatalog, Patient, Review, User
from app.services import interventions as iv
from app.services.audit import write_audit

DECISIONS = ("approve", "modify", "reject")


def submit_review(db: Session, user: User, patient_id: int, decision: str, comment: str | None,
                  cancel_intervention_ids: list[int] | None = None,
                  add_catalog_ids: list[int] | None = None) -> Review:
    if user.role not in ("clinician", "admin"):
        raise HTTPException(403, "Only clinicians can review high-risk flags")
    if decision not in DECISIONS:
        raise HTTPException(422, f"decision must be one of {DECISIONS}")
    if decision in ("modify", "reject") and not (comment and comment.strip()):
        raise HTTPException(422, "A comment is required when modifying or rejecting")
    patient = repo.get_patient(db, patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")

    ivs = repo.patient_interventions(db, patient_id)
    snapshot = {
        "score": patient.current_score, "tier": patient.current_tier,
        "drivers": patient.current_drivers,
        "interventions": [{"id": i.id, "type": i.intervention_type, "status": i.status} for i in ivs],
    }
    last_score = patient.scores[-1] if patient.scores else None
    review = Review(patient_id=patient_id, score_id=last_score.id if last_score else None,
                    reviewer_id=user.id, decision=decision, comment=comment,
                    model_version=last_score.model_version if last_score else "n/a", ai_snapshot=snapshot)
    db.add(review)

    if decision == "reject":
        patient.review_status = "rejected"
        for i in ivs:
            if i.status != "completed":
                i.status = "cancelled"
    else:
        patient.review_status = "approved" if decision == "approve" else "modified"
        if decision == "modify":
            for i in ivs:
                if i.id in (cancel_intervention_ids or []):
                    i.status = "cancelled"
            for cid in add_catalog_ids or []:
                c = db.get(InterventionCatalog, cid)
                if c:
                    db.add(Intervention(
                        patient_id=patient_id, catalog_id=c.id, intervention_type=c.intervention_type,
                        resource=c.resource, description=c.description,
                        rationale=f"Added by clinician {user.name}", status="planned",
                        expected_risk_reduction=c.expected_risk_reduction, owner_role=c.owner_role,
                        effort_level=c.effort_level, cost=c.cost))
        for i in ivs:
            if i.status == "suggested":
                i.status = "planned"
    write_audit(db, user.email, f"CLINICIAN_{decision.upper()}", "patient", patient_id,
                {"comment": comment, "ai": snapshot, "model_version": review.model_version})
    db.commit()
    events.publish("review", patient_id=patient_id, decision=decision)
    return review


def queue(db: Session, limit: int = 100) -> list[dict]:
    pts = db.scalars(select(Patient).where(Patient.review_status == "pending")
                     .order_by(Patient.current_score.desc().nulls_last()).limit(limit)).all()
    ivs = repo.interventions_for(db, [p.id for p in pts])
    return [{
        "patient_id": p.id, "mrn": p.mrn, "name": p.name, "department": p.department,
        "score": p.current_score, "tier": p.current_tier, "ci_low": p.current_ci_low,
        "ci_high": p.current_ci_high, "drivers": p.current_drivers,
        "model_version": p.scores[-1].model_version if p.scores else None,
        "discharge_date": p.discharge_date,
        "interventions": [iv.serialize(i) for i in ivs.get(p.id, [])],
    } for p in pts]


def history(db: Session, patient_id: int | None = None, limit: int = 100) -> list[dict]:
    stmt = select(Review, User.name, Patient.mrn).join(User, User.id == Review.reviewer_id) \
        .join(Patient, Patient.id == Review.patient_id).order_by(Review.id.desc()).limit(limit)
    if patient_id:
        stmt = stmt.where(Review.patient_id == patient_id)
    return [{"id": r.id, "patient_id": r.patient_id, "mrn": mrn, "reviewer": name, "decision": r.decision,
             "comment": r.comment, "model_version": r.model_version, "ai": r.ai_snapshot,
             "created_at": r.created_at} for r, name, mrn in db.execute(stmt).all()]
