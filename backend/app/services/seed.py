"""Demo data: users, intervention catalogue, ~2,000 scored patients with reviews and follow-ups."""
import csv
import logging
import random
from datetime import timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.docstore import get_docs
from app.models import (Encounter, Followup, Intervention, InterventionCatalog, Patient,
                        RiskScore, User, utcnow)
from app.services import reviews, scoring
from app.services.patients import random_name
from ml import data as ml_data
from ml.config import DATA_DIR
from ml.features import diag_group
from ml.inference import get_model

log = logging.getLogger("carebridge.seed")

DEMO_USERS = [("clinician@demo", "Dr. Anika Rao", "clinician"),
              ("coordinator@demo", "Neha Kapoor", "care_coordinator"),
              ("admin@demo", "Admin User", "admin")]
DEMO_PASSWORD = "demo1234"
DEPT_BY_GROUP = {"circulatory": "Cardiology", "diabetes": "Endocrinology", "respiratory": "Pulmonology",
                 "genitourinary": "Nephrology"}
DEPTS = ["Cardiology", "Endocrinology", "Pulmonology", "Nephrology", "Internal Medicine"]
TABLES = ["audit_log", "reviews", "followups", "interventions", "risk_scores", "encounters", "patients"]
NOTES_DONE = ["Patient reached; symptoms stable, medications confirmed.",
              "Spoke with caregiver; appointment booked.",
              "Medication list reviewed by phone; no concerns."]


def seed_users(db: Session) -> None:
    for email, name, role in DEMO_USERS:
        if not db.scalar(select(User.id).where(User.email == email)):
            db.add(User(email=email, name=name, role=role, password_hash=hash_password(DEMO_PASSWORD)))
    db.commit()


def seed_patient_users(db: Session) -> None:
    """Create up to 10 patient portal accounts linked to real Patient records."""
    patients = db.scalars(select(Patient).limit(10)).all()
    for p in patients:
        email = f"patient.{p.mrn.lower()}@carebridge"
        if not db.scalar(select(User.id).where(User.email == email)):
            db.add(User(email=email, name=p.name, role="patient",
                        password_hash=hash_password("patient123"),
                        patient_id=p.id))
    db.commit()


def seed_catalog(db: Session) -> None:
    if db.scalar(select(InterventionCatalog.id).limit(1)):
        return
    with open(DATA_DIR / "interventions.csv", newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            db.add(InterventionCatalog(
                intervention_type=r["intervention_type"], trigger_driver=r["trigger_driver"],
                description=r["description"], effort_level=r["effort_level"], minutes=int(r["minutes"]),
                cost=float(r["cost"]), expected_risk_reduction=float(r["expected_risk_reduction"]),
                owner_role=r["owner_role"], resource=r["resource"]))
    db.commit()


def reset_data(db: Session) -> None:
    """Admin-only wipe of demo data. Raw DELETEs bypass the ORM audit-immutability guard on purpose."""
    if db.get_bind().dialect.name == "postgresql":
        # Nullify the FK from users -> patients before truncating, so users are preserved
        db.execute(text("UPDATE users SET patient_id = NULL WHERE patient_id IS NOT NULL"))
        db.execute(text(f"TRUNCATE TABLE {', '.join(TABLES)} RESTART IDENTITY CASCADE"))
    else:
        for t in TABLES:
            db.execute(text(f"DELETE FROM {t}"))
    db.commit()
    docs = get_docs()
    for c in ("explanations", "discharge_summaries", "reminder_logs", "whatif_runs"):
        docs[c].delete_many({})


def register_model_version() -> None:
    import json

    from ml.config import CARD_PATH

    if CARD_PATH.exists():
        card = json.loads(CARD_PATH.read_text())
        get_docs()["model_versions"].replace_one({"version": card["version"]}, card, upsert=True)


def seed_demo(db: Session, n: int = 2000, seed: int = 7) -> dict:
    rng = random.Random(seed)
    reset_data(db)
    seed_users(db)
    seed_catalog(db)
    register_model_version()
    clin = db.scalar(select(User).where(User.email == "clinician@demo"))
    coord = db.scalar(select(User).where(User.email == "coordinator@demo"))
    now = utcnow()

    df = ml_data.load_clean()
    df = df.sample(n=min(n, len(df)), random_state=seed).reset_index(drop=True)
    patients: list[Patient] = []
    kinds: list[str] = []
    for i, r in df.iterrows():
        k = rng.random()
        kind = "inpatient" if k < 0.12 else "recent" if k < 0.40 else "historic"
        if kind == "inpatient":
            dis = now + timedelta(days=rng.randint(0, 6), hours=rng.randint(0, 8))
        elif kind == "recent":
            dis = now - timedelta(days=rng.randint(1, 28), hours=rng.randint(0, 20))
        else:
            dis = now - timedelta(days=rng.randint(31, 360))
        los = int(r["time_in_hospital"])
        g = diag_group(r["diag_1"])
        dept = DEPT_BY_GROUP.get(g) if rng.random() < 0.7 else None
        p = Patient(
            mrn=f"MRN{100001 + i}", name=random_name(rng), language=rng.choices(
                ["en", "hi", "te", "ta"], [0.4, 0.25, 0.2, 0.15])[0],
            age=r["age"], race=r["race"], gender=r["gender"],
            admission_type_id=int(r["admission_type_id"]),
            discharge_disposition_id=int(r["discharge_disposition_id"]),
            admission_source_id=int(r["admission_source_id"]), time_in_hospital=los,
            num_lab_procedures=int(r["num_lab_procedures"]), num_procedures=int(r["num_procedures"]),
            num_medications=int(r["num_medications"]), number_outpatient=int(r["number_outpatient"]),
            number_emergency=int(r["number_emergency"]), number_inpatient=int(r["number_inpatient"]),
            diag_1=str(r["diag_1"])[:10], diag_2=str(r["diag_2"])[:10], diag_3=str(r["diag_3"])[:10],
            number_diagnoses=int(r["number_diagnoses"]), a1c_result=r["A1Cresult"], insulin=r["insulin"],
            med_change=r["change"], diabetes_med=r["diabetesMed"],
            department=dept or rng.choice(DEPTS), admit_date=dis - timedelta(days=los),
            discharge_date=dis, discharged=kind != "inpatient",
            readmitted_30d=bool(r["target"]) if kind == "historic" else None,
            assignee_id=coord.id if kind != "historic" else None)
        patients.append(p)
        kinds.append(kind)
    db.add_all(patients)
    db.flush()
    db.add_all(Encounter(patient_id=p.id, department=p.department, admit_date=p.admit_date,
                         discharge_date=p.discharge_date, los=p.time_in_hospital,
                         diag_group=diag_group(p.diag_1),
                         readmitted_30d=p.readmitted_30d if k == "historic" else (
                             True if (k == "recent" and rng.random() < 0.06) else (None if k == "inpatient" else False)))
                  for p, k in zip(patients, kinds))

    results: list[dict] = []
    for s in range(0, len(patients), 500):
        results += scoring.score_patients(patients[s:s + 500])
    sink: list[dict] = []
    thr = get_model().thresholds["medium"]
    for p, k, res in zip(patients, kinds, results):
        live = k != "historic"
        if live and res["score"] >= thr:
            _history(db, p, res, rng, now)
        scoring.apply_score(db, p, res, trigger="clinical_update" if p.current_score else "initial",
                            workflow=live, explain_sink=sink)
    db.commit()
    if sink:
        get_docs()["explanations"].insert_many(sink)

    pend = db.scalars(select(Patient).where(Patient.review_status == "pending")
                      .order_by(Patient.current_score.desc())).all()
    handled = 0
    for p in pend[: int(len(pend) * 0.4)]:
        d = rng.choices(["approve", "modify", "reject"], [0.65, 0.25, 0.10])[0]
        comment = None if d == "approve" else "Reviewed chart; adjusted plan to match patient circumstances."
        reviews.submit_review(db, clin, p.id, d, comment)
        handled += 1
    _progress_workflow(db, rng, now)
    seed_followup_states(db, rng, now)
    return {"patients": len(patients), "pending_reviews": len(pend) - handled}


def _history(db: Session, p: Patient, res: dict, rng: random.Random, now) -> None:
    final = res["score"]
    warn = rng.random() < 0.10 and final > 0.1
    steps = rng.randint(2, 4)
    vals = [max(0.01, final * rng.uniform(0.75, 1.1)) for _ in range(steps)]
    if warn:
        vals[-1] = max(0.01, final - rng.uniform(0.06, 0.1))
    for j, v in enumerate(vals):
        db.add(RiskScore(patient_id=p.id, score=round(v, 4), ci_low=round(v * 0.8, 4), ci_high=round(v * 1.2, 4),
                         tier=get_model().tier(v), model_version=res["model_version"], drivers=res["drivers"][:5],
                         trigger="initial" if j == 0 else rng.choice(["lab_update", "medication_update"]),
                         created_at=now - timedelta(days=(steps - j) * 2)))
    db.flush()
    p.current_score = vals[-1]


def _progress_workflow(db: Session, rng: random.Random, now) -> None:
    """Move some approved/medium-tier interventions to active/completed (review gate respected)."""
    rows = db.scalars(select(Intervention).join(Patient, Patient.id == Intervention.patient_id)
                      .where(Intervention.status.in_(("planned", "suggested")))).all()
    for i in rows:
        p = db.get(Patient, i.patient_id)
        if p.current_tier == "High" and p.review_status not in ("approved", "modified"):
            continue
        r = rng.random()
        if r < 0.30:
            i.status = "active"
        elif r < 0.40:
            i.status = "completed"
        elif r < 0.5 and i.status == "suggested":
            i.status = "planned"
    db.commit()


def seed_followup_states(db: Session, rng: random.Random, now) -> None:
    for f in db.scalars(select(Followup)):
        if f.due_date > now:
            continue
        r = rng.random()
        if r < 0.50:
            f.status, f.outcome_notes = "completed", rng.choice(NOTES_DONE)
            if f.kind.startswith("30-day") and rng.random() < 0.08:
                f.readmitted_flag = True
                db.get(Patient, f.patient_id).readmitted_30d = True
        elif r < 0.62:
            f.status = "contacted"
        elif r < 0.72:
            f.status, f.outcome_notes = "missed", "No answer after 2 attempts."
        elif r < 0.78:
            f.status, f.outcome_notes = "escalated", "Escalated to clinician: patient reports worsening symptoms."
    db.commit()
