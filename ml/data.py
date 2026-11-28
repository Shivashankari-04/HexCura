"""Dataset loading, cleaning and a synthetic fallback with the same columns."""
from __future__ import annotations

import io
import urllib.request
import zipfile

import numpy as np
import pandas as pd

from ml.config import DATA_DIR, EXPIRED_OR_HOSPICE, RAW_CSV, RANDOM_STATE, UCI_URL

AGES = [f"[{a}-{a + 10})" for a in range(0, 100, 10)]
ICD_POOL = (
    ["428", "410", "414", "401", "427", "250.8", "250.01", "250.6", "486", "491",
     "493", "518", "585", "599", "786", "788", "560", "578", "820", "715", "V57",
     "153", "162", "E909", "276", "038"]
)


def download() -> bool:
    """Try the UCI download. Returns True on success."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(UCI_URL, timeout=60) as resp:
            blob = resp.read()
        with zipfile.ZipFile(io.BytesIO(blob)) as zf:
            name = next(n for n in zf.namelist() if n.endswith("diabetic_data.csv"))
            RAW_CSV.write_bytes(zf.read(name))
        return True
    except Exception as exc:  # noqa: BLE001 - offline is an expected case
        print(f"[data] download failed ({exc}); using synthetic fallback")
        return False


def synthetic(n: int = 12000, seed: int = RANDOM_STATE) -> pd.DataFrame:
    """Realistic synthetic data with the UCI column layout."""
    rng = np.random.default_rng(seed)
    age_idx = np.clip(rng.normal(6.3, 1.6, n).round().astype(int), 0, 9)
    inpatient = rng.poisson(0.35, n)
    emergency = rng.poisson(0.2, n)
    outpatient = rng.poisson(0.4, n)
    los = np.clip(rng.gamma(2.2, 2.0, n).round().astype(int) + 1, 1, 14)
    meds = np.clip(rng.normal(14 + los * 0.8, 6, n).round().astype(int), 1, 80)
    labs = np.clip(rng.normal(30 + los * 3, 14, n).round().astype(int), 1, 130)
    procs = rng.integers(0, 7, n)
    ndiag = np.clip(rng.normal(7, 2, n).round().astype(int), 1, 16)
    a1c = rng.choice(["None", "Norm", ">7", ">8"], n, p=[0.75, 0.05, 0.08, 0.12])
    insulin = rng.choice(["No", "Steady", "Up", "Down"], n, p=[0.45, 0.30, 0.13, 0.12])
    change = rng.choice(["No", "Ch"], n, p=[0.55, 0.45])
    dmed = rng.choice(["Yes", "No"], n, p=[0.77, 0.23])
    disch = rng.choice([1, 3, 6, 2, 22, 5], n, p=[0.6, 0.12, 0.12, 0.05, 0.07, 0.04])
    adm_t = rng.choice([1, 2, 3, 6], n, p=[0.53, 0.19, 0.18, 0.10])
    adm_s = rng.choice([7, 1, 4, 6], n, p=[0.55, 0.30, 0.10, 0.05])
    diags = np.array(ICD_POOL)
    logit = (
        -3.25 + 0.55 * np.log1p(inpatient) * 2 + 0.25 * emergency
        + 0.07 * los + 0.012 * meds + 0.08 * (ndiag - 7)
        + 0.15 * (age_idx > 7) + 0.25 * (insulin == "Up")
        + 0.2 * (a1c == ">8") + 0.35 * np.isin(disch, [3, 6, 22, 5])
        + 0.05 * outpatient + rng.normal(0, 0.35, n)
    )
    p = 1 / (1 + np.exp(-logit))
    y = rng.random(n) < p
    readmitted = np.where(y, "<30", np.where(rng.random(n) < 0.35, ">30", "NO"))
    df = pd.DataFrame({
        "encounter_id": np.arange(1, n + 1) * 100,
        "patient_nbr": np.arange(1, n + 1) * 7 + 1000,
        "race": rng.choice(["Caucasian", "AfricanAmerican", "Hispanic", "Asian", "Other"],
                           n, p=[0.74, 0.19, 0.02, 0.01, 0.04]),
        "gender": rng.choice(["Female", "Male"], n, p=[0.54, 0.46]),
        "age": [AGES[i] for i in age_idx],
        "admission_type_id": adm_t,
        "discharge_disposition_id": disch,
        "admission_source_id": adm_s,
        "time_in_hospital": los,
        "num_lab_procedures": labs,
        "num_procedures": procs,
        "num_medications": meds,
        "number_outpatient": outpatient,
        "number_emergency": emergency,
        "number_inpatient": inpatient,
        "diag_1": rng.choice(diags, n),
        "diag_2": rng.choice(diags, n),
        "diag_3": rng.choice(diags, n),
        "number_diagnoses": ndiag,
        "A1Cresult": a1c,
        "insulin": insulin,
        "change": change,
        "diabetesMed": dmed,
        "readmitted": readmitted,
    })
    return df


def load_raw() -> pd.DataFrame:
    """UCI CSV if present/downloadable, else synthetic (persisted for reuse)."""
    if not RAW_CSV.exists():
        if not download():
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            synthetic().to_csv(RAW_CSV, index=False)
    return pd.read_csv(RAW_CSV, na_values="?", low_memory=False)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Drop expired/hospice, dedupe by patient (first encounter), add target."""
    df = df[~df["discharge_disposition_id"].isin(EXPIRED_OR_HOSPICE)].copy()
    df = df.sort_values("encounter_id").drop_duplicates("patient_nbr", keep="first")
    for col in ("race", "diag_1", "diag_2", "diag_3"):
        df[col] = df[col].fillna("Unknown")
    df["A1Cresult"] = df["A1Cresult"].fillna("None")
    df["gender"] = df["gender"].where(df["gender"].isin(["Male", "Female"]), "Unknown")
    df["target"] = (df["readmitted"] == "<30").astype(int)
    return df.reset_index(drop=True)


def load_clean() -> pd.DataFrame:
    return clean(load_raw())
