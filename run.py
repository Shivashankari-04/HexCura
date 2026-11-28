#!/usr/bin/env python
"""CareBridge task runner. Pure Python: no make, no IDE needed.

    python run.py setup     create .venv, install deps, create .env, fetch data, train the model
    python run.py doctor    check .env, the Supabase connection, model and data
    python run.py seed      load ~2,000 scored demo patients into the database
    python run.py api       start the API on http://localhost:8000  (docs at /docs)
    python run.py web       start the UI on http://localhost:5173   (needs Node.js)
    python run.py test      run the backend tests (no database needed)
    python run.py verify    end-to-end smoke test against the running API
    python run.py all       setup + doctor + seed + api
"""
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def sh(cmd: list, cwd: Path = ROOT, env: dict | None = None) -> None:
    print("\n$", " ".join(str(c) for c in cmd))
    code = subprocess.call([str(c) for c in cmd], cwd=cwd, env={**os.environ, **(env or {})})
    if code:
        sys.exit(code)


def env_paths() -> dict:
    return {"PYTHONPATH": os.pathsep.join([str(ROOT), str(ROOT / "backend")])}


def setup() -> None:
    if not PY.exists():
        print("Creating virtual environment ...")
        venv.create(VENV, with_pip=True)
    sh([PY, "-m", "pip", "install", "--upgrade", "pip"])
    sh([PY, "-m", "pip", "install", "-r", "backend/requirements-dev.txt"])
    if not (ROOT / ".env").exists():
        shutil.copy(ROOT / ".env.example", ROOT / ".env")
        print("\nCreated .env: open it and paste your Supabase DATABASE_URL.")
    sh([PY, "scripts/download_data.py"], env=env_paths())
    sh([PY, "-m", "ml.train"], env=env_paths())


def need_venv() -> None:
    if not PY.exists():
        sys.exit("Run `python run.py setup` first.")


def web() -> None:
    npm = shutil.which("npm")
    if not npm:
        sys.exit("Node.js is needed to run the UI locally (https://nodejs.org). "
                 "Alternatively deploy the frontend to Vercel and point it at this API.")
    fe = ROOT / "frontend"
    if not (fe / "node_modules").exists():
        sh([npm, "install"], cwd=fe)
    sh([npm, "run", "dev"], cwd=fe)


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd == "setup":
        setup()
    elif cmd == "doctor":
        need_venv(); sh([PY, "scripts/doctor.py"], env=env_paths())
    elif cmd == "train":
        need_venv(); sh([PY, "-m", "ml.train"], env=env_paths()); sh([PY, "-m", "ml.score_all"], env=env_paths())
    elif cmd == "seed":
        need_venv(); sh([PY, "scripts/seed_demo.py"] + sys.argv[2:], env=env_paths())
    elif cmd == "api":
        need_venv()
        sh([PY, "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000"], cwd=ROOT / "backend", env=env_paths())
    elif cmd == "web":
        web()
    elif cmd == "test":
        need_venv(); sh([PY, "-m", "pytest", "-q"], cwd=ROOT / "backend", env=env_paths())
    elif cmd == "verify":
        need_venv(); sh([PY, "scripts/verify.py"] + sys.argv[2:], env=env_paths())
    elif cmd == "all":
        setup()
        sh([PY, "scripts/doctor.py"], env=env_paths())
        sh([PY, "scripts/seed_demo.py"], env=env_paths())
        sh([PY, "-m", "uvicorn", "app.main:app", "--port", "8000"], cwd=ROOT / "backend", env=env_paths())
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
