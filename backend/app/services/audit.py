import hashlib
import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, utcnow

GENESIS = "0" * 64


def _digest(prev: str, ts: datetime, actor: str, action: str, entity: str, entity_id, detail) -> str:
    payload = json.dumps([ts.isoformat(), actor, action, entity, entity_id, detail], sort_keys=True, default=str)
    return hashlib.sha256((prev + payload).encode()).hexdigest()


def write_audit(db: Session, actor: str, action: str, entity: str, entity_id: int | None,
                detail: dict, ts: datetime | None = None) -> AuditLog:
    db.flush()
    last = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(1)).first()
    prev = last.hash if last else GENESIS
    ts = (ts or utcnow()).replace(microsecond=0)  # MySQL DATETIME has no fractions
    row = AuditLog(ts=ts, actor=actor, action=action, entity=entity, entity_id=entity_id,
                   detail=detail, prev_hash=prev, hash=_digest(prev, ts, actor, action, entity, entity_id, detail))
    db.add(row)
    return row


def verify_chain(db: Session) -> bool:
    prev = GENESIS
    for r in db.scalars(select(AuditLog).order_by(AuditLog.id)):
        if r.prev_hash != prev or r.hash != _digest(prev, r.ts, r.actor, r.action, r.entity, r.entity_id, r.detail):
            return False
        prev = r.hash
    return True
