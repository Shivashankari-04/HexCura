"""Explainability trust layer: drivers, confidence interval, 'why this intervention'."""
from sqlalchemy.orm import Session

from app import repositories as repo
from app.db.docstore import get_docs
from app.models import Patient
from app.services import interventions as iv


def explanation(db: Session, p: Patient) -> dict:
    doc = None
    try:
        doc = get_docs()["explanations"].find_one({"patient_id": p.id}, sort=[("created_at", -1)])
    except Exception:  # noqa: BLE001 - fall back to the copy kept on the patient row
        pass
    drivers = (doc or {}).get("drivers") or p.current_drivers or []
    ups = [d for d in drivers if d["direction"] == "up"]
    hist = repo.score_history(db, p.id)
    return {
        "patient_id": p.id, "score": p.current_score, "tier": p.current_tier,
        "confidence_interval": [p.current_ci_low, p.current_ci_high],
        "ci_note": "Range reflects disagreement between calibration folds; wider = less certain.",
        "model_version": hist[-1].model_version if hist else None,
        "drivers": drivers,
        "summary": ("Main reasons for elevated risk: " + "; ".join(d["text"] for d in ups[:3]) + ".")
        if ups else "No strong risk-increasing drivers.",
        "why_interventions": [{"type": i.intervention_type, "status": i.status, "why": i.rationale,
                               "expected_risk_reduction": i.expected_risk_reduction}
                              for i in repo.patient_interventions(db, p.id) if i.status != "cancelled"],
        "review_gate": {"required": p.current_tier == "High", "status": p.review_status,
                        "can_activate_interventions": not iv.review_gate_blocks(p, "active")},
    }
