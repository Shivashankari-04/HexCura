"""Document store on top of the SQL database (Postgres JSONB on Supabase, JSON elsewhere).

Replaces MongoDB: exposes the small Mongo-style API the services use
(insert_one / insert_many / find_one / find().sort().limit() / replace_one / update_one /
delete_many) so SHAP payloads, discharge packs, reminder logs, model versions and what-if
runs stay schemaless documents. `patient_id` and `token` are indexed columns for fast lookup.
"""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Any

from sqlalchemy import JSON, DateTime, Integer, String, delete, insert, select, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.sql import Base, SessionLocal
from app.models import utcnow

_JSON = JSON().with_variant(JSONB(), "postgresql")


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    collection: Mapped[str] = mapped_column(String(40), index=True)
    patient_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    token: Mapped[str | None] = mapped_column(String(40), index=True, nullable=True)
    data: Mapped[dict] = mapped_column(_JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


def _clean(v: Any) -> Any:
    """Make a document JSON-safe (datetimes -> ISO strings, drop _id)."""
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items() if k != "_id"}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    return v


def _columns(doc: dict) -> dict:
    pid = doc.get("patient_id")
    tok = doc.get("token")
    return {"patient_id": pid if isinstance(pid, int) else None, "token": tok if isinstance(tok, str) else None}


def _to_doc(row: Document) -> dict:
    d = dict(row.data)
    d["_id"] = str(row.id)
    return d


class Cursor:
    def __init__(self, docs: list[dict]):
        self._docs = docs

    def sort(self, key: str | list, direction: int = 1) -> "Cursor":
        if isinstance(key, list):
            key, direction = key[0]
        self._docs.sort(key=lambda d: str(d.get(key) or ""), reverse=direction < 0)
        return self

    def limit(self, n: int) -> "Cursor":
        self._docs = self._docs[:n]
        return self

    def __iter__(self):
        return iter(self._docs)


class Collection:
    def __init__(self, name: str):
        self.name = name

    def _select(self, flt: dict | None):
        stmt = select(Document).where(Document.collection == self.name)
        rest: dict = {}
        for k, v in (flt or {}).items():
            if k == "_id":
                try:
                    stmt = stmt.where(Document.id == int(v))
                except (TypeError, ValueError):
                    stmt = stmt.where(Document.id == -1)
            elif k == "patient_id":
                stmt = stmt.where(Document.patient_id == v)
            elif k == "token":
                stmt = stmt.where(Document.token == v)
            else:
                rest[k] = v  # matched in Python (only used on tiny collections)
        return stmt, rest

    def _rows(self, s, flt: dict | None) -> list[Document]:
        stmt, rest = self._select(flt)
        rows = list(s.scalars(stmt.order_by(Document.id)))
        return [r for r in rows if all(r.data.get(k) == v for k, v in rest.items())]

    def insert_one(self, doc: dict) -> SimpleNamespace:
        data = _clean(doc)
        with SessionLocal() as s:
            row = Document(collection=self.name, data=data, **_columns(data))
            s.add(row)
            s.commit()
            return SimpleNamespace(inserted_id=str(row.id))

    def insert_many(self, docs: list[dict]) -> None:
        rows = []
        for d in docs:
            data = _clean(d)
            rows.append({"collection": self.name, "data": data, "created_at": utcnow(), **_columns(data)})
        with SessionLocal() as s:
            for i in range(0, len(rows), 500):
                s.execute(insert(Document), rows[i:i + 500])
            s.commit()

    def find(self, flt: dict | None = None) -> Cursor:
        with SessionLocal() as s:
            return Cursor([_to_doc(r) for r in self._rows(s, flt)])

    def find_one(self, flt: dict | None = None, sort: list | None = None) -> dict | None:
        docs = self.find(flt)
        if sort:
            docs.sort(sort)
        items = list(docs)
        return items[0] if items else None

    def replace_one(self, flt: dict, doc: dict, upsert: bool = False) -> None:
        data = _clean(doc)
        with SessionLocal() as s:
            rows = self._rows(s, flt)
            if rows:
                rows[0].data = data
                for k, v in _columns(data).items():
                    setattr(rows[0], k, v)
            elif upsert:
                s.add(Document(collection=self.name, data=data, **_columns(data)))
            s.commit()

    def update_one(self, flt: dict, update_doc: dict) -> None:
        with SessionLocal() as s:
            rows = self._rows(s, flt)
            if rows:
                merged = dict(rows[0].data)
                merged.update(_clean(update_doc.get("$set", {})))
                rows[0].data = merged  # reassign so the JSON change is detected
            s.commit()

    def delete_many(self, flt: dict | None = None) -> None:
        with SessionLocal() as s:
            if flt:
                for r in self._rows(s, flt):
                    s.delete(r)
            else:
                s.execute(delete(Document).where(Document.collection == self.name))
            s.commit()


class DocStore:
    def __getitem__(self, name: str) -> Collection:
        return Collection(name)

    def ping(self) -> None:
        with SessionLocal() as s:
            s.execute(select(1))


_store = DocStore()


def get_docs() -> DocStore:
    return _store
