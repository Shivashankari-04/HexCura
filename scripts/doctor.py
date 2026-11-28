"""Pre-flight check: python scripts/doctor.py  (or: python run.py doctor)"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

ok = True


def line(good: bool, msg: str, hint: str = "") -> None:
    global ok
    ok &= good
    print(("[ OK ] " if good else "[FAIL] ") + msg + (f"\n       -> {hint}" if hint and not good else ""))


env = ROOT / ".env"
line(env.exists(), ".env file present", "copy .env.example to .env and set DATABASE_URL")
try:
    from sqlalchemy import text

    from app.core.config import get_settings
    from app.db.sql import engine

    url = get_settings().database_url
    line("YOUR_PASSWORD" not in url and "YOUR_PROJECT_REF" not in url, "DATABASE_URL is filled in",
         "paste your Supabase pooler connection string into .env")
    with engine.connect() as c:
        version = c.execute(text("select version()")).scalar()
    line(True, f"database reachable ({engine.dialect.name}): {str(version)[:48]}")
except Exception as exc:  # noqa: BLE001
    line(False, f"database connection failed: {type(exc).__name__}",
         "use the Supabase POOLER string (Project -> Connect), URL-encode special characters in the password "
         "(@ -> %40), and check the project isn't paused")

from ml.config import CARD_PATH, MODEL_PATH, RAW_CSV  # noqa: E402

line(MODEL_PATH.exists(), "trained model present", "run: python run.py train")
line(RAW_CSV.exists(), f"dataset present ({RAW_CSV.name})", "run: python scripts/download_data.py (falls back to synthetic)")
print("\nAll good." if ok else "\nFix the items above, then re-run.")
sys.exit(0 if ok else 1)
