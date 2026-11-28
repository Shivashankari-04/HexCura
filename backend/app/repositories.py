"""Data-access helpers (all SQL lives here or in services' aggregate queries)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Intervention, InterventionCatalog, Patient, RiskScore


def get_patient(db: Session, patient_id: int) -> Patient | None:
    return db.get(Patient, patient_id)


def list_catalog(db: Session) -> list[InterventionCatalog]:
    return list(db.scalars(select(InterventionCatalog)))


def patient_interventions(db: Session, patient_id: int) -> list[Intervention]:
    return list(db.scalars(select(Intervention).where(Intervention.patient_id == patient_id)
                           .order_by(Intervention.expected_risk_reduction.desc())))


def score_history(db: Session, patient_id: int) -> list[RiskScore]:
    return list(db.scalars(select(RiskScore).where(RiskScore.patient_id == patient_id)
                           .order_by(RiskScore.id)))


def interventions_for(db: Session, patient_ids: list[int]) -> dict[int, list[Intervention]]:
    out: dict[int, list[Intervention]] = {}
    if not patient_ids:
        return out
    for i in db.scalars(select(Intervention).where(Intervention.patient_id.in_(patient_ids))
                        .where(Intervention.status != "cancelled")):
        out.setdefault(i.patient_id, []).append(i)
    return out
