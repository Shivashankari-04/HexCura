import logging
from datetime import timedelta

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.docstore import get_docs
from app.models import Followup, Patient, utcnow
from app.services.i18n import LANGS, t

log = logging.getLogger("carebridge.reminders")


def _fallback(first: str, lang: str, kind: str, due) -> list[dict]:
    """Same contract as the Java service, used when it is unreachable."""
    lang = lang if lang in LANGS else "en"
    date = due.strftime("%d %b")
    text = t(lang, "remind", name=first, kind=kind, date=date)
    return [{"sendAt": (due - timedelta(days=2)).isoformat(), "channel": "SMS", "text": text},
            {"sendAt": (due - timedelta(hours=3)).isoformat(), "channel": "WhatsApp", "text": text}]


def schedule(db: Session, f: Followup, p: Patient) -> dict:
    payload = {"patientRef": p.mrn, "firstName": p.name.split()[0], "language": p.language,
               "kind": f.kind, "dueDate": f.due_date.isoformat()}
    source, messages = "reminder-service", None
    try:
        r = httpx.post(f"{get_settings().reminder_service_url}/reminders/schedule", json=payload, timeout=3)
        r.raise_for_status()
        messages = r.json()["messages"]
    except Exception as exc:  # noqa: BLE001
        log.warning("reminder-service unavailable (%s); using built-in generator", type(exc).__name__)
        source, messages = "built-in-fallback", _fallback(payload["firstName"], p.language, f.kind, f.due_date)
    doc = {"followup_id": f.id, "patient_id": p.id, "messages": messages, "source": source,
           "status": "scheduled", "created_at": utcnow()}
    res = get_docs()["reminder_logs"].insert_one(doc)
    return {"log_id": str(res.inserted_id), "source": source, "status": "scheduled", "messages": messages}


def simulate_send(log_id: str) -> dict:
    coll = get_docs()["reminder_logs"]
    if not coll.find_one({"_id": log_id}):
        raise HTTPException(404, "Reminder not found")
    coll.update_one({"_id": log_id}, {"$set": {"status": "sent (simulated)", "sent_at": utcnow()}})
    return {"log_id": log_id, "status": "sent (simulated)"}


def logs_for(patient_id: int) -> list[dict]:
    out = []
    for d in get_docs()["reminder_logs"].find({"patient_id": patient_id}).sort("created_at", -1).limit(20):
        d["log_id"] = str(d.pop("_id"))
        out.append(d)
    return out
