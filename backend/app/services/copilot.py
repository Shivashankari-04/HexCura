"""Grounded Care Copilot: answers only from stored patient data and cites the fields used."""
import json
import re

from sqlalchemy.orm import Session

from app import repositories as repo
from app.models import Patient
from app.services import llm
from app.services.worklist import days_to_discharge


def _facts(db: Session, p: Patient) -> dict:
    ivs = repo.patient_interventions(db, p.id)
    hist = repo.score_history(db, p.id)
    return {
        "score": p.current_score, "tier": p.current_tier, "ci": [p.current_ci_low, p.current_ci_high],
        "drivers": p.current_drivers or [], "review_status": p.review_status,
        "early_warning": p.early_warning,
        "interventions": [(i.intervention_type, i.status, i.rationale) for i in ivs if i.status != "cancelled"],
        "followups": [(f.kind, f.status, f.due_date.date().isoformat()) for f in p.followups],
        "history": [round(h.score, 3) for h in hist][-6:],
        "days_to_discharge": days_to_discharge(p),
    }


def _pct(x) -> str:
    return f"{round((x or 0) * 100)}%"


def answer(db: Session, p: Patient, question: str) -> dict:
    f = _facts(db, p)
    q = question.lower()
    cites: list[str] = []
    ups = [d for d in f["drivers"] if d["direction"] == "up"]

    if re.search(r"trend|rising|warning|history|changed", q):
        cites = ["risk_history", "early_warning"]
        text = f"Recent risk scores: {f['history']}. " + (
            "Early warning: risk has risen after a recent update." if f["early_warning"] else "No early warning.")
    elif re.search(r"why|risk|driver|reason|high", q):
        cites = ["current_score", "current_tier"] + [d["feature"] for d in ups[:3]]
        lines = [f"Risk is {_pct(f['score'])} ({f['tier']}, range {_pct(f['ci'][0])}-{_pct(f['ci'][1])})."]
        lines += [f"- {d['text']}" for d in ups[:3]] or ["- No strong risk-increasing drivers found."]
        text = "\n".join(lines)
    elif re.search(r"first|priorit|next|do|action|recommend|intervention", q):
        todo = [i for i in f["interventions"] if i[1] in ("suggested", "planned", "active")]
        cites = ["interventions", "review_status"]
        if f["tier"] == "High" and f["review_status"] == "pending":
            text = "A clinician must review this High-risk flag first. Interventions cannot go active until it is approved."
        elif todo:
            t0 = todo[0]
            text = f"Start with: {t0[0]} ({t0[1]}). Why: {t0[2]}."
            if len(todo) > 1:
                text += " Then: " + "; ".join(x[0] for x in todo[1:3]) + "."
        else:
            text = "No open interventions are stored for this patient."
    elif re.search(r"follow|call|due|overdue|appointment", q):
        cites = ["followups"]
        text = "; ".join(f"{k} - {s}, due {d}" for k, s, d in f["followups"]) or "No follow-ups are scheduled."
    elif re.search(r"discharge|when|leave|home", q):
        cites = ["discharge_date"]
        d = f["days_to_discharge"]
        text = f"Discharge is in {d} day(s)." if d >= 0 else f"Discharged {-d} day(s) ago."
    else:
        cites = ["current_score", "current_tier", "review_status"]
        text = (f"{p.name}: {f['tier']} risk ({_pct(f['score'])}), review status: {f['review_status']}. "
                "Ask about drivers, what to do first, follow-ups, trend, or discharge timing.")

    out = {"answer": text, "cited_fields": cites, "source": "rules", "grounded": True}
    refined = llm.chat(
        "You are a clinical care-coordination assistant. Answer ONLY using the JSON facts provided. "
        "If the facts do not contain the answer, say you don't know. Never add clinical facts, doses or "
        "diagnoses. Keep it under 90 words. You support, not replace, clinician judgement.",
        f"FACTS: {json.dumps(f, default=str)}\nQUESTION: {question}\nDRAFT: {text}")
    if refined:
        out.update(answer=refined, source="llm+facts")
    return out
