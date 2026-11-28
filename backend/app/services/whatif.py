"""Counterfactual what-if simulator and capacity-aware intervention optimizer."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.db.docstore import get_docs
from app.models import Intervention, InterventionCatalog, Patient, utcnow
from app.services import scoring
from app.services.worklist import days_to_discharge, priority
from ml.inference import get_model

DEFAULT_CAPACITY = {"call": 25, "med_review": 10, "pcp_appt": 8, "education": 10,
                    "social_work": 5, "home_visit": 4, "transport": 6}


def relevance(trigger: str, drivers: list[dict]) -> float:
    if trigger == "any":
        return 0.5
    return 1.0 if any(d["feature"] == trigger and d["direction"] == "up" for d in drivers) else 0.4


def whatif(db: Session, patient: Patient, catalog_ids: list[int], overrides: dict | None) -> dict:
    model = get_model()
    base = scoring.score_patients([patient])[0]
    after_edit = scoring.score_patients([patient], overrides)[0] if overrides else base
    p = after_edit["score"]
    drivers = after_edit["drivers"]
    applied, factor = [], 1.0
    cats = db.scalars(select(InterventionCatalog).where(InterventionCatalog.id.in_(catalog_ids or [0]))).all()
    seen_types = set()
    for c in sorted(cats, key=lambda c: -c.expected_risk_reduction):
        if c.intervention_type in seen_types:
            continue
        seen_types.add(c.intervention_type)
        eff = c.expected_risk_reduction * relevance(c.trigger_driver, drivers)
        factor *= 1 - eff
        applied.append({"catalog_id": c.id, "type": c.intervention_type, "relative_reduction": round(eff, 3)})
    new = round(p * factor, 4)
    out = {
        "baseline": {"score": base["score"], "tier": base["tier"]},
        "after_edits": {"score": after_edit["score"], "tier": after_edit["tier"]},
        "after_interventions": {"score": new, "tier": model.tier(new)},
        "absolute_drop": round(base["score"] - new, 4),
        "relative_drop_pct": round(100 * (base["score"] - new) / base["score"], 1) if base["score"] else 0,
        "applied": applied, "overrides": overrides or {},
        "note": "Intervention effect = catalogue expected reduction scaled by driver relevance; "
                "edits are re-scored by the model. Estimates, not guarantees.",
    }
    try:
        get_docs()["whatif_runs"].insert_one({**out, "patient_id": patient.id, "created_at": utcnow()})
    except Exception:  # noqa: BLE001
        pass
    return out


def optimize(db: Session, capacity: dict | None = None, department: str | None = None) -> dict:
    """Greedy knapsack: maximise expected absolute risk reduction under per-resource daily capacity."""
    from datetime import timedelta

    cap = {**DEFAULT_CAPACITY, **(capacity or {})}
    remaining = dict(cap)
    now = utcnow()
    stmt = (select(Intervention, Patient).join(Patient, Patient.id == Intervention.patient_id)
            .where(Intervention.status.in_(("suggested", "planned")))
            .where(Patient.review_status != "rejected")
            .where(Patient.discharge_date >= now - timedelta(days=30)))
    if department:
        stmt = stmt.where(Patient.department == department)
    minutes = {c.id: c.minutes for c in repo.list_catalog(db)}
    cands = []
    for i, p in db.execute(stmt).all():
        mins = max(minutes.get(i.catalog_id, 20), 1)
        d = days_to_discharge(p, now)
        gain = (p.current_score or 0) * i.expected_risk_reduction * (1 + 0.3 * (priority(1, d, p.discharged) - 1))
        cands.append({"i": i, "p": p, "gain": gain, "ratio": gain / mins, "mins": mins})
    cands.sort(key=lambda c: -c["ratio"])
    plan, per_patient, total, used_min = [], {}, 0.0, 0
    for c in cands:
        i, p = c["i"], c["p"]
        if remaining.get(i.resource, 0) <= 0:
            continue
        n = per_patient.get(p.id, 0)
        if n >= 2:
            continue
        gain = c["gain"] * (0.7 if n else 1.0)
        remaining[i.resource] -= 1
        per_patient[p.id] = n + 1
        total += gain
        used_min += c["mins"]
        plan.append({
            "intervention_id": i.id, "patient_id": p.id, "mrn": p.mrn, "name": p.name, "tier": p.current_tier,
            "department": p.department, "score": p.current_score, "type": i.intervention_type,
            "resource": i.resource, "owner_role": i.owner_role, "minutes": c["mins"],
            "expected_reduction": round(gain, 4), "needs_clinician_review": p.review_status == "pending",
            "rationale": i.rationale})
    return {
        "capacity": cap, "remaining": remaining, "items": plan, "count": len(plan),
        "expected_readmissions_avoided": round(total, 2), "staff_minutes": used_min,
        "candidates_considered": len(cands),
        "note": "Items marked needs_clinician_review cannot be activated until a clinician approves.",
    }
