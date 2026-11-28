"""Shared paths and constants for the ML pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ARTIFACT_DIR = Path(__file__).resolve().parent / "artifacts"
RAW_CSV = DATA_DIR / "diabetic_data.csv"
MODEL_PATH = ARTIFACT_DIR / "model.joblib"
CARD_PATH = ARTIFACT_DIR / "model_card.json"

UCI_URL = (
    "https://archive.ics.uci.edu/static/public/296/"
    "diabetes+130-us+hospitals+for+years+1999-2008.zip"
)

# Raw dataset columns the app ingests (same names as the UCI file).
RAW_FIELDS = [
    "race", "gender", "age", "admission_type_id", "discharge_disposition_id",
    "admission_source_id", "time_in_hospital", "num_lab_procedures",
    "num_procedures", "num_medications", "number_outpatient",
    "number_emergency", "number_inpatient", "diag_1", "diag_2", "diag_3",
    "number_diagnoses", "A1Cresult", "insulin", "change", "diabetesMed",
]

EXPIRED_OR_HOSPICE = {11, 13, 14, 19, 20, 21}

# Tier cut-offs are learned at training time (top 15% High, next 25% Medium)
# and can be overridden at runtime via TIER_MEDIUM / TIER_HIGH env vars.
HIGH_QUANTILE = 0.85
MEDIUM_QUANTILE = 0.60
RANDOM_STATE = 42
