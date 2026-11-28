from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer,
                        String, Text, event)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.sql import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(120), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(30))
    password_hash: Mapped[str] = mapped_column(String(200))
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patients.id"), nullable=True)


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[int] = mapped_column(primary_key=True)
    mrn: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(String(5), default="en")
    # demographics
    age: Mapped[str] = mapped_column(String(12), default="[60-70)")
    race: Mapped[str] = mapped_column(String(30), default="Unknown")
    gender: Mapped[str] = mapped_column(String(10), default="Unknown")
    # encounter / clinical features (UCI column semantics)
    admission_type_id: Mapped[int] = mapped_column(Integer, default=1)
    discharge_disposition_id: Mapped[int] = mapped_column(Integer, default=1)
    admission_source_id: Mapped[int] = mapped_column(Integer, default=7)
    time_in_hospital: Mapped[int] = mapped_column(Integer, default=3)
    num_lab_procedures: Mapped[int] = mapped_column(Integer, default=30)
    num_procedures: Mapped[int] = mapped_column(Integer, default=0)
    num_medications: Mapped[int] = mapped_column(Integer, default=10)
    number_outpatient: Mapped[int] = mapped_column(Integer, default=0)
    number_emergency: Mapped[int] = mapped_column(Integer, default=0)
    number_inpatient: Mapped[int] = mapped_column(Integer, default=0)
    diag_1: Mapped[str] = mapped_column(String(10), default="250")
    diag_2: Mapped[str] = mapped_column(String(10), default="Unknown")
    diag_3: Mapped[str] = mapped_column(String(10), default="Unknown")
    number_diagnoses: Mapped[int] = mapped_column(Integer, default=5)
    a1c_result: Mapped[str] = mapped_column(String(8), default="None")
    insulin: Mapped[str] = mapped_column(String(8), default="No")
    med_change: Mapped[str] = mapped_column(String(4), default="No")
    diabetes_med: Mapped[str] = mapped_column(String(4), default="Yes")
    # workflow
    department: Mapped[str] = mapped_column(String(40), default="Internal Medicine")
    admit_date: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    discharge_date: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    discharged: Mapped[bool] = mapped_column(Boolean, default=False)
    readmitted_30d: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    review_status: Mapped[str] = mapped_column(String(20), default="not_required")
    current_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_tier: Mapped[str | None] = mapped_column(String(8), nullable=True)
    current_ci_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_ci_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_drivers: Mapped[list | None] = mapped_column(JSON, nullable=True)
    early_warning: Mapped[bool] = mapped_column(Boolean, default=False)

    scores: Mapped[list["RiskScore"]] = relationship(back_populates="patient", order_by="RiskScore.id")
    interventions: Mapped[list["Intervention"]] = relationship(back_populates="patient")
    followups: Mapped[list["Followup"]] = relationship(back_populates="patient")

    __table_args__ = (Index("ix_pat_dept", "department"), Index("ix_pat_tier", "current_tier"),
                      Index("ix_pat_dis", "discharge_date"))


class Encounter(Base):
    __tablename__ = "encounters"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"))
    department: Mapped[str] = mapped_column(String(40))
    admit_date: Mapped[datetime] = mapped_column(DateTime)
    discharge_date: Mapped[datetime] = mapped_column(DateTime, index=True)
    los: Mapped[int] = mapped_column(Integer)
    diag_group: Mapped[str] = mapped_column(String(20))
    readmitted_30d: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class RiskScore(Base):
    __tablename__ = "risk_scores"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    score: Mapped[float] = mapped_column(Float)
    ci_low: Mapped[float] = mapped_column(Float)
    ci_high: Mapped[float] = mapped_column(Float)
    tier: Mapped[str] = mapped_column(String(8))
    model_version: Mapped[str] = mapped_column(String(30))
    drivers: Mapped[list] = mapped_column(JSON)
    trigger: Mapped[str] = mapped_column(String(40), default="initial")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    patient: Mapped[Patient] = relationship(back_populates="scores")


class InterventionCatalog(Base):
    __tablename__ = "intervention_catalog"
    id: Mapped[int] = mapped_column(primary_key=True)
    intervention_type: Mapped[str] = mapped_column(String(80))
    trigger_driver: Mapped[str] = mapped_column(String(40), index=True)
    description: Mapped[str] = mapped_column(String(255))
    effort_level: Mapped[str] = mapped_column(String(10))
    minutes: Mapped[int] = mapped_column(Integer)
    cost: Mapped[float] = mapped_column(Float)
    expected_risk_reduction: Mapped[float] = mapped_column(Float)
    owner_role: Mapped[str] = mapped_column(String(40))
    resource: Mapped[str] = mapped_column(String(20))


class Intervention(Base):
    __tablename__ = "interventions"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    catalog_id: Mapped[int | None] = mapped_column(ForeignKey("intervention_catalog.id"), nullable=True)
    intervention_type: Mapped[str] = mapped_column(String(80))
    resource: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(255))
    rationale: Mapped[str] = mapped_column(Text)
    expected_risk_reduction: Mapped[float] = mapped_column(Float)
    owner_role: Mapped[str] = mapped_column(String(40))
    effort_level: Mapped[str] = mapped_column(String(10), default="Low")
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    # suggested -> planned -> active -> completed | cancelled
    status: Mapped[str] = mapped_column(String(15), default="suggested")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    patient: Mapped[Patient] = relationship(back_populates="interventions")


class Followup(Base):
    __tablename__ = "followups"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    kind: Mapped[str] = mapped_column(String(60))
    due_date: Mapped[datetime] = mapped_column(DateTime, index=True)
    # pending | contacted | completed | missed | escalated
    status: Mapped[str] = mapped_column(String(15), default="pending")
    outcome_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    readmitted_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    patient: Mapped[Patient] = relationship(back_populates="followups")


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    score_id: Mapped[int | None] = mapped_column(ForeignKey("risk_scores.id"), nullable=True)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(10))  # approve | modify | reject
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_version: Mapped[str] = mapped_column(String(30))
    ai_snapshot: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AuditLog(Base):
    """Append-only, hash-chained. UPDATE/DELETE via the ORM is blocked."""

    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    actor: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(40), index=True)
    entity: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[dict] = mapped_column(JSON)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


@event.listens_for(AuditLog, "before_update")
@event.listens_for(AuditLog, "before_delete")
def _audit_immutable(*_args):
    raise PermissionError("audit_log is immutable")
