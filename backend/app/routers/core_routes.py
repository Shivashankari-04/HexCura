"""Auth, patients, worklist, interventions, reviews, follow-ups."""
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import repositories as repo
from app import schemas as s
from app.core.security import create_token, current_user, require_roles, verify_password
from app.db.sql import get_db
from app.models import Followup, InterventionCatalog, Patient, User
from app.services import explain, followups as fu, interventions as iv, patients as ps
from app.services import reminders, reviews as rv, scoring, whatif, worklist as wl
from app.services.audit import write_audit

router = APIRouter()
STAFF = Depends(current_user)
CLIN = Depends(require_roles("clinician"))
COORD = Depends(require_roles("care_coordinator", "clinician"))


def _patient(db: Session, patient_id: int) -> Patient:
    p = repo.get_patient(db, patient_id)
    if not p:
        raise HTTPException(404, "Patient not found")
    return p


# ---------- auth ----------
@router.post("/auth/login", tags=["auth"])
def login(body: s.LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    return {"access_token": create_token(user.id, user.role), "token_type": "bearer",
            "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role}}


@router.get("/auth/me", tags=["auth"])
def me(user: User = STAFF):
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


@router.get("/users", tags=["auth"])
def users(db: Session = Depends(get_db), user: User = STAFF):
    return [{"id": u.id, "name": u.name, "role": u.role} for u in db.scalars(select(User))]


# ---------- patients ----------
@router.post("/patients/ingest", tags=["patients"])
def ingest_json(body: s.PatientIn, db: Session = Depends(get_db), user: User = COORD):
    p = ps.create_patient(db, user, body)
    return ps.serialize(p)


@router.post("/patients/ingest/csv", tags=["patients"])
async def ingest_csv(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = COORD):
    return ps.ingest_csv(db, user, await file.read())


@router.get("/patients", tags=["patients"])
def list_patients(q: str | None = None, department: str | None = None, tier: str | None = None,
                  limit: int = Query(50, le=200), offset: int = 0, db: Session = Depends(get_db),
                  user: User = STAFF):
    return ps.list_patients(db, q, department, tier, limit, offset)


@router.get("/patients/{patient_id}", tags=["patients"])
def get_patient(patient_id: int, db: Session = Depends(get_db), user: User = STAFF):
    return ps.detail(db, _patient(db, patient_id))


@router.post("/patients/{patient_id}/score", tags=["patients"])
def rescore(patient_id: int, db: Session = Depends(get_db), user: User = COORD):
    p = _patient(db, patient_id)
    scoring.score_and_save(db, p, trigger="manual_rescore", actor=user.email)
    return ps.detail(db, p)


@router.patch("/patients/{patient_id}/clinical", tags=["patients"])
def clinical_update(patient_id: int, body: s.ClinicalUpdate, db: Session = Depends(get_db), user: User = COORD):
    p = _patient(db, patient_id)
    scoring.update_clinical(db, user, p, body.changes)
    return ps.detail(db, p)


@router.post("/score/batch", tags=["patients"])
def score_batch(patient_ids: list[int], db: Session = Depends(get_db), user: User = COORD):
    done = []
    for pid in patient_ids[:200]:
        p = _patient(db, pid)
        row = scoring.score_and_save(db, p, trigger="batch", actor=user.email)
        done.append({"patient_id": pid, "score": row.score, "tier": row.tier})
    return {"scored": done}


@router.get("/patients/{patient_id}/explanation", tags=["patients"])
def explanation(patient_id: int, db: Session = Depends(get_db), user: User = STAFF):
    return explain.explanation(db, _patient(db, patient_id))


@router.post("/patients/{patient_id}/whatif", tags=["innovation"])
def run_whatif(patient_id: int, body: s.WhatIfIn, db: Session = Depends(get_db), user: User = STAFF):
    return whatif.whatif(db, _patient(db, patient_id), body.catalog_ids, body.overrides)


@router.patch("/patients/{patient_id}/assign", tags=["patients"])
def assign(patient_id: int, body: s.AssignIn, db: Session = Depends(get_db), user: User = COORD):
    p = _patient(db, patient_id)
    p.assignee_id = body.assignee_id
    write_audit(db, user.email, "ASSIGN", "patient", p.id, {"assignee_id": body.assignee_id})
    db.commit()
    return ps.serialize(p)


# ---------- worklist / plan ----------
@router.get("/worklist", tags=["worklist"])
def worklist(tier: str | None = None, department: str | None = None, review_status: str | None = None,
             assignee_id: int | None = None, q: str | None = None, include_closed: bool = False,
             limit: int = Query(200, le=500), offset: int = 0, db: Session = Depends(get_db),
             user: User = STAFF):
    tiers = (tier,) if tier else ("High", "Medium")
    return wl.worklist(db, tiers, department, review_status, assignee_id, include_closed, q, limit, offset)


@router.post("/plan/optimize", tags=["innovation"])
def optimize(body: s.OptimizeIn, db: Session = Depends(get_db), user: User = STAFF):
    return whatif.optimize(db, body.capacity, body.department)


# ---------- interventions ----------
@router.get("/catalog", tags=["interventions"])
def catalog(db: Session = Depends(get_db), user: User = STAFF):
    return [{"id": c.id, "type": c.intervention_type, "trigger_driver": c.trigger_driver,
             "description": c.description, "effort": c.effort_level, "resource": c.resource,
             "expected_risk_reduction": c.expected_risk_reduction, "owner_role": c.owner_role}
            for c in repo.list_catalog(db)]


@router.get("/patients/{patient_id}/interventions", tags=["interventions"])
def get_interventions(patient_id: int, db: Session = Depends(get_db), user: User = STAFF):
    _patient(db, patient_id)
    return [iv.serialize(i) for i in repo.patient_interventions(db, patient_id)]


@router.post("/patients/{patient_id}/interventions", tags=["interventions"])
def add_intervention(patient_id: int, body: s.InterventionIn, db: Session = Depends(get_db), user: User = COORD):
    return iv.serialize(iv.add_from_catalog(db, user, _patient(db, patient_id), body.catalog_id, body.status))


@router.patch("/interventions/{intervention_id}", tags=["interventions"])
def patch_intervention(intervention_id: int, body: s.InterventionPatch, db: Session = Depends(get_db),
                       user: User = COORD):
    return iv.serialize(iv.update_status(db, user, intervention_id, body.status))


# ---------- clinician review ----------
@router.get("/reviews/queue", tags=["reviews"])
def review_queue(db: Session = Depends(get_db), user: User = STAFF):
    return rv.queue(db)


@router.get("/reviews", tags=["reviews"])
def review_history(patient_id: int | None = None, db: Session = Depends(get_db), user: User = STAFF):
    return rv.history(db, patient_id)


@router.post("/reviews", tags=["reviews"])
def submit_review(body: s.ReviewIn, db: Session = Depends(get_db), user: User = CLIN):
    r = rv.submit_review(db, user, body.patient_id, body.decision, body.comment,
                         body.cancel_intervention_ids, body.add_catalog_ids)
    return {"id": r.id, "decision": r.decision, "patient_id": r.patient_id}


# ---------- follow-ups ----------
@router.get("/followups", tags=["followups"])
def get_followups(status: str | None = None, overdue: bool = False, patient_id: int | None = None,
                  db: Session = Depends(get_db), user: User = STAFF):
    return fu.list_followups(db, status, overdue, patient_id)


@router.patch("/followups/{followup_id}", tags=["followups"])
def patch_followup(followup_id: int, body: s.FollowupPatch, db: Session = Depends(get_db), user: User = COORD):
    return fu.update(db, user, followup_id, body.status, body.outcome_notes, body.readmitted_flag,
                     body.assignee_id)


@router.post("/followups/{followup_id}/reminders", tags=["followups"])
def schedule_reminder(followup_id: int, db: Session = Depends(get_db), user: User = COORD):
    f = db.get(Followup, followup_id)
    if not f:
        raise HTTPException(404, "Follow-up not found")
    return reminders.schedule(db, f, db.get(Patient, f.patient_id))


@router.post("/reminders/{log_id}/send", tags=["followups"])
def send_reminder(log_id: str, user: User = COORD):
    return reminders.simulate_send(log_id)


@router.get("/patients/{patient_id}/reminders", tags=["followups"])
def patient_reminders(patient_id: int, user: User = STAFF):
    return reminders.logs_for(patient_id)


# ---------- patient portal ----------

def _require_patient(user: User = Depends(current_user)) -> User:
    if user.role != "patient":
        raise HTTPException(403, "Patient access only")
    return user


PATIENT_DEP = Depends(_require_patient)

ICD9_LABELS = {
    "250": "Diabetes Mellitus",
    "428": "Heart Failure",
    "414": "Coronary Artery Disease",
    "401": "Hypertension",
    "276": "Fluid/Electrolyte Disorder",
    "427": "Cardiac Dysrhythmia",
    "518": "Pulmonary Collapse",
    "584": "Acute Kidney Failure",
    "585": "Chronic Kidney Disease",
    "403": "Hypertensive Renal Disease",
    "491": "Chronic Bronchitis",
    "496": "COPD",
    "486": "Pneumonia",
    "272": "Lipid Disorder",
    "710": "Autoimmune Disease",
    "715": "Osteoarthrosis",
    "V58": "Aftercare/Medication Management",
    "599": "Urinary Tract Disorder",
}

ADMISSION_TYPES = {1: "Emergency", 2: "Urgent", 3: "Elective", 4: "Newborn", 5: "Not Available",
                   6: "NULL", 7: "Trauma Center", 8: "Not Mapped"}
DISCHARGE_TYPES = {1: "Discharged to Home", 2: "Short-term Hospital", 3: "SNF", 4: "ICF",
                   5: "Another Type of Facility", 6: "Home Health Care", 7: "AMA",
                   11: "Expired", 13: "Hospice / Home", 14: "Hospice / Facility", 18: "NULL",
                   19: "Expired at Home – Medically Ill", 20: "Expired in a Medical Facility",
                   21: "Expired — Place Unknown", 22: "Discharged / Transferred to Another Rehab",
                   25: "Not Mapped", 26: "Unknown / Invalid", 30: "Still Patient"}

INSULIN_LABELS = {"Up": "Insulin Increased", "Down": "Insulin Decreased",
                  "Steady": "Insulin Maintained", "No": "No Insulin"}


def _icd9_label(code: str) -> str:
    if not code or code in ("?", "Unknown"):
        return "Unknown"
    for prefix in [code[:3], code[:2]]:
        if prefix in ICD9_LABELS:
            return ICD9_LABELS[prefix]
    return f"Code {code}"


@router.get("/patient/me", tags=["patient-portal"])
def portal_me(user: User = PATIENT_DEP, db: Session = Depends(get_db)):
    if not user.patient_id:
        raise HTTPException(404, "No patient record linked to this account")
    p = db.get(Patient, user.patient_id)
    if not p:
        raise HTTPException(404, "Patient record not found")
    return {
        "id": p.id, "name": p.name, "mrn": p.mrn, "age": p.age.replace("[", "").replace(")", "").replace("-", " – "),
        "gender": p.gender, "race": p.race, "department": p.department,
        "admit_date": p.admit_date.isoformat() if p.admit_date else None,
        "discharge_date": p.discharge_date.isoformat() if p.discharge_date else None,
        "time_in_hospital": p.time_in_hospital,
        "admission_type": ADMISSION_TYPES.get(p.admission_type_id, "Unknown"),
        "discharge_disposition": DISCHARGE_TYPES.get(p.discharge_disposition_id, "Unknown"),
    }


@router.get("/patient/history", tags=["patient-portal"])
def portal_history(user: User = PATIENT_DEP, db: Session = Depends(get_db)):
    if not user.patient_id:
        raise HTTPException(404, "No patient record linked")
    p = db.get(Patient, user.patient_id)
    if not p:
        raise HTTPException(404, "Patient record not found")
    return {
        "diagnoses": [
            {"code": p.diag_1, "label": _icd9_label(p.diag_1), "primary": True},
            {"code": p.diag_2, "label": _icd9_label(p.diag_2), "primary": False},
            {"code": p.diag_3, "label": _icd9_label(p.diag_3), "primary": False},
        ],
        "number_diagnoses": p.number_diagnoses,
        "num_lab_procedures": p.num_lab_procedures,
        "num_procedures": p.num_procedures,
        "time_in_hospital": p.time_in_hospital,
        "past_visits": {
            "inpatient": p.number_inpatient,
            "outpatient": p.number_outpatient,
            "emergency": p.number_emergency,
        },
        "a1c_result": p.a1c_result if p.a1c_result not in ("None", "?") else "Not tested",
    }


@router.get("/patient/medications", tags=["patient-portal"])
def portal_medications(user: User = PATIENT_DEP, db: Session = Depends(get_db)):
    if not user.patient_id:
        raise HTTPException(404, "No patient record linked")
    p = db.get(Patient, user.patient_id)
    if not p:
        raise HTTPException(404, "Patient record not found")
    return {
        "num_medications": p.num_medications,
        "insulin": INSULIN_LABELS.get(p.insulin, p.insulin),
        "insulin_raw": p.insulin,
        "med_change": "Yes — medications were adjusted during your visit" if p.med_change == "Ch" else "No changes during this visit",
        "diabetes_med": "Yes" if p.diabetes_med == "Yes" else "No",
        "a1c_result": p.a1c_result if p.a1c_result not in ("None", "?") else "Not tested",
    }


@router.get("/patient/followups", tags=["patient-portal"])
def portal_followups(user: User = PATIENT_DEP, db: Session = Depends(get_db)):
    if not user.patient_id:
        raise HTTPException(404, "No patient record linked")
    rows = db.scalars(
        select(Followup).where(Followup.patient_id == user.patient_id).order_by(Followup.due_date)
    ).all()
    now = __import__("datetime").datetime.utcnow()
    result = []
    for f in rows:
        overdue = f.due_date < now and f.status == "pending"
        result.append({
            "id": f.id, "kind": f.kind, "due_date": f.due_date.isoformat(),
            "status": "overdue" if overdue else f.status,
            "outcome_notes": f.outcome_notes,
        })
    return result
