import logging

import pandas as pd
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core import events
from app.db.docstore import get_docs
from app.models import Patient, RiskScore, utcnow
from app.services import interventions as iv
from app.services.audit import write_audit
from ml.inference import get_model

log = logging.getLogger("carebridge.scoring")

# patient column -> UCI raw column
COLMAP = {"a1c_result": "A1Cresult", "med_change": "change", "diabetes_med": "diabetesMed"}
RAW_COLUMNS = ["race", "gender", "age", "admission_type_id", "discharge_disposition_id",
               "admission_source_id", "time_in_hospital", "num_lab_procedures", "num_procedures",
               "num_medications", "number_outpatient", "number_emergency", "number_inpatient",
               "diag_1", "diag_2", "diag_3", "number_diagnoses", "a1c_result", "insulin",
               "med_change", "diabetes_med"]
EDITABLE = {"time_in_hospital", "num_lab_procedures", "num_procedures", "num_medications",
            "number_outpatient", "number_emergency", "number_inpatient", "number_diagnoses",
            "a1c_result", "insulin", "med_change", "diabetes_med", "discharge_disposition_id",
            "admission_type_id"}


def raw_frame(patients: list[Patient], overrides: dict | None = None) -> pd.DataFrame:
    rows = []
    for p in patients:
        d = {COLMAP.get(c, c): getattr(p, c) for c in RAW_COLUMNS}
        for k, v in (overrides or {}).items():
            if k in EDITABLE:
                d[COLMAP.get(k, k)] = v
        rows.append(d)
    return pd.DataFrame(rows)


def score_patients(patients: list[Patient], overrides: dict | None = None) -> list[dict]:
    return get_model().score_raw(raw_frame(patients, overrides), top_k=8)


def apply_score(db: Session, patient: Patient, result: dict, trigger: str = "initial",
                actor: str = "system", created_at=None, workflow: bool = True,
                explain_sink: list | None = None) -> RiskScore:
    prev = patient.current_score
    row = RiskScore(patient_id=patient.id, score=result["score"], ci_low=result["ci_low"],
                    ci_high=result["ci_high"], tier=result["tier"], model_version=result["model_version"],
                    drivers=result["drivers"][:5], trigger=trigger, created_at=created_at or utcnow())
    db.add(row)
    db.flush()
    patient.current_score, patient.current_tier = result["score"], result["tier"]
    patient.current_ci_low, patient.current_ci_high = result["ci_low"], result["ci_high"]
    patient.current_drivers = result["drivers"][:5]
    patient.early_warning = bool(prev is not None and trigger != "initial" and result["score"] - prev >= 0.05)
    doc = {"patient_id": patient.id, "score_id": row.id, "model_version": result["model_version"],
           "score": result["score"], "ci": [result["ci_low"], result["ci_high"]],
           "drivers": result["drivers"], "created_at": row.created_at}
    if explain_sink is not None:
        explain_sink.append(doc)
    else:
        try:
            get_docs()["explanations"].insert_one(doc)
        except Exception:  # noqa: BLE001 - top drivers are also kept on the patient row
            log.warning("explanation document write failed for patient_id=%s", patient.id)
    if not workflow:
        return row

    if result["tier"] == "High":
        if patient.review_status in ("not_required", "rejected"):
            patient.review_status = "pending"
            write_audit(db, actor, "AI_FLAG_HIGH_RISK", "patient", patient.id,
                        {"score": result["score"], "model_version": result["model_version"],
                         "top_drivers": [d["feature"] for d in result["drivers"][:3]]})
    elif patient.review_status == "pending":
        patient.review_status = "not_required"
    iv.recommend(db, patient, result["drivers"])
    iv.ensure_followups(db, patient)
    return row


def score_and_save(db: Session, patient: Patient, trigger: str, actor: str = "system") -> RiskScore:
    result = score_patients([patient])[0]
    row = apply_score(db, patient, result, trigger, actor)
    db.commit()
    events.publish("risk_update", patient_id=patient.id, tier=patient.current_tier,
                   early_warning=patient.early_warning)
    return row


def update_clinical(db: Session, actor, patient: Patient, changes: dict) -> RiskScore:
    bad = set(changes) - EDITABLE
    if bad:
        raise HTTPException(422, f"Not editable: {sorted(bad)}")
    for k, v in changes.items():
        setattr(patient, k, v)
    write_audit(db, actor.email, "CLINICAL_UPDATE", "patient", patient.id, {"fields": sorted(changes)})
    return score_and_save(db, patient, trigger="clinical_update", actor=actor.email)
