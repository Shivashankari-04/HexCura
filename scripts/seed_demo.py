"""Seed demo users, the intervention catalogue and ~2,000 scored patients.

Run from the repo root:  python scripts/seed_demo.py [N]     (or: python run.py seed)
Requires DATABASE_URL (Supabase) in .env and a trained model (python -m ml.train).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.db import docstore  # noqa: E402,F401  (registers the documents table)
from app.db.sql import Base, SessionLocal, engine, harden_postgres  # noqa: E402
from app.services import seed  # noqa: E402

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    Base.metadata.create_all(engine)
    harden_postgres()
    with SessionLocal() as db:
        print("Seeding", n, "patients ... (about a minute)")
        print(seed.seed_demo(db, n))
    print("Done. Demo logins: clinician@demo / coordinator@demo / admin@demo  (password: demo1234)")
