import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["REMINDER_SERVICE_URL"] = "http://127.0.0.1:9"  # unreachable -> exercises fallback
os.environ["TIER_MEDIUM"] = "0.12"
os.environ["TIER_HIGH"] = "0.22"

import pytest  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def tiny_model(tmp_path_factory):
    """Train a model on synthetic data into a temp dir (no network, no repo artifacts touched)."""
    import ml.data as data
    import ml.inference as inference
    import ml.train as train

    tmp = tmp_path_factory.mktemp("ml")
    data.RAW_CSV = tmp / "diabetic_data.csv"
    data.DATA_DIR = tmp
    data.download = lambda: False
    train.ARTIFACT_DIR, train.MODEL_PATH, train.CARD_PATH = tmp, tmp / "model.joblib", tmp / "card.json"
    inference.MODEL_PATH = train.MODEL_PATH
    train.train()
    inference._model = None
    yield


@pytest.fixture(scope="session")
def client(tiny_model):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def login(client, email: str) -> dict:
    r = client.post("/auth/login", json={"email": email, "password": "demo1234"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def coord(client):
    return login(client, "coordinator@demo")


@pytest.fixture(scope="session")
def clinician(client):
    return login(client, "clinician@demo")


HIGH = dict(age="[80-90)", number_inpatient=6, number_emergency=4, time_in_hospital=12,
            num_medications=40, number_diagnoses=9, insulin="Up", a1c_result=">8",
            discharge_disposition_id=3, diag_1="428", diag_2="250.01", diag_3="585",
            days_until_discharge=1, department="Cardiology")
LOW = dict(age="[30-40)", number_inpatient=0, number_emergency=0, time_in_hospital=1,
           num_medications=3, number_diagnoses=2, insulin="No", a1c_result="Norm",
           diag_1="820", days_until_discharge=5)
