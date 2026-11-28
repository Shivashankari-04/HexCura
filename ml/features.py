"""Feature engineering and plain-English driver descriptions."""
from __future__ import annotations

import numpy as np
import pandas as pd

DIAG_GROUPS = ["circulatory", "respiratory", "digestive", "diabetes", "injury",
               "musculoskeletal", "genitourinary", "neoplasms", "other"]
CHRONIC = {"circulatory", "respiratory", "diabetes", "genitourinary", "neoplasms"}
DISCHARGE = {"home": [1, 8], "snf": [3, 4, 5], "homehealth": [6, 7, 9, 10, 12, 15, 16, 17],
             }
ADMISSION = {"emergency": [1], "urgent": [2], "elective": [3]}

BASE = ["age_mid", "time_in_hospital", "num_lab_procedures", "num_procedures",
        "num_medications", "number_outpatient", "number_emergency", "number_inpatient",
        "number_diagnoses", "prior_visits_total", "comorbidity_count", "insulin_change",
        "insulin_use", "med_changed", "diabetes_med", "a1c_tested", "a1c_high"]
FEATURE_COLUMNS = (
    BASE
    + [f"diag_{g}" for g in DIAG_GROUPS]
    + ["discharge_home", "discharge_snf", "discharge_homehealth", "discharge_other"]
    + ["adm_emergency", "adm_urgent", "adm_elective", "adm_other"]
)


def diag_group(code) -> str:
    s = str(code)
    if s.startswith("250"):
        return "diabetes"
    if s[:1] in ("V", "E") or s in ("nan", "Unknown", "None", ""):
        return "other"
    try:
        v = float(s)
    except ValueError:
        return "other"
    if 390 <= v <= 459 or v == 785:
        return "circulatory"
    if 460 <= v <= 519 or v == 786:
        return "respiratory"
    if 520 <= v <= 579 or v == 787:
        return "digestive"
    if 800 <= v <= 999:
        return "injury"
    if 710 <= v <= 739:
        return "musculoskeletal"
    if 580 <= v <= 629 or v == 788:
        return "genitourinary"
    if 140 <= v <= 239:
        return "neoplasms"
    return "other"


def _age_mid(age: str) -> float:
    try:
        lo = int(str(age).strip("[()] ").split("-")[0])
        return lo + 5.0
    except ValueError:
        return 65.0


def primary_group(raw: pd.DataFrame) -> pd.Series:
    return raw["diag_1"].map(diag_group)


def build_matrix(raw: pd.DataFrame) -> pd.DataFrame:
    """Turn raw UCI-style rows into the model matrix (fixed column order)."""
    r = raw.reset_index(drop=True)
    out = pd.DataFrame(index=r.index)
    out["age_mid"] = r["age"].map(_age_mid)
    for c in ("time_in_hospital", "num_lab_procedures", "num_procedures", "num_medications",
              "number_outpatient", "number_emergency", "number_inpatient", "number_diagnoses"):
        out[c] = pd.to_numeric(r[c], errors="coerce").fillna(0)
    out["prior_visits_total"] = out["number_outpatient"] + out["number_emergency"] + out["number_inpatient"]
    groups = pd.DataFrame({k: r[k].map(diag_group) for k in ("diag_1", "diag_2", "diag_3")})
    out["comorbidity_count"] = groups.apply(lambda row: len(CHRONIC & set(row)), axis=1)
    out["insulin_change"] = r["insulin"].isin(["Up", "Down"]).astype(int)
    out["insulin_use"] = (r["insulin"] != "No").astype(int)
    out["med_changed"] = (r["change"] == "Ch").astype(int)
    out["diabetes_med"] = (r["diabetesMed"] == "Yes").astype(int)
    a1c = r["A1Cresult"].fillna("None")
    out["a1c_tested"] = (a1c != "None").astype(int)
    out["a1c_high"] = a1c.isin([">7", ">8"]).astype(int)
    pg = groups["diag_1"]
    for g in DIAG_GROUPS:
        out[f"diag_{g}"] = (pg == g).astype(int)
    d = pd.to_numeric(r["discharge_disposition_id"], errors="coerce").fillna(1).astype(int)
    known = []
    for name, ids in DISCHARGE.items():
        out[f"discharge_{name}"] = d.isin(ids).astype(int)
        known += ids
    out["discharge_other"] = (~d.isin(known)).astype(int)
    a = pd.to_numeric(r["admission_type_id"], errors="coerce").fillna(1).astype(int)
    known = []
    for name, ids in ADMISSION.items():
        out[f"adm_{name}"] = a.isin(ids).astype(int)
        known += ids
    out["adm_other"] = (~a.isin(known)).astype(int)
    return out[FEATURE_COLUMNS].astype(float)


def _n(v: float) -> str:
    return str(int(round(v)))


def describe(feature: str, value: float, contribution: float) -> str:
    """Plain-English driver sentence for one feature/value."""
    up = contribution > 0
    verb = "raises" if up else "lowers"
    v = value
    simple = {
        "age_mid": f"Age around {_n(v)} {verb} risk",
        "time_in_hospital": f"{_n(v)}-day hospital stay {verb} risk",
        "num_lab_procedures": f"{_n(v)} lab tests during the stay {verb} risk",
        "num_procedures": f"{_n(v)} procedures during the stay {verb} risk",
        "num_medications": f"{_n(v)} medications {verb} risk (medication complexity)",
        "number_outpatient": f"{_n(v)} outpatient visits in the past year {verb} risk",
        "number_emergency": f"{_n(v)} emergency visits in the past year {verb} risk",
        "number_inpatient": f"{_n(v)} prior inpatient stays in the past year {verb} risk",
        "number_diagnoses": f"{_n(v)} recorded diagnoses {verb} risk",
        "prior_visits_total": f"{_n(v)} total prior visits {verb} risk",
        "comorbidity_count": f"{_n(v)} chronic condition groups {verb} risk",
        "insulin_change": ("Insulin dose was changed" if v else "No insulin dose change") + f" - {verb} risk",
        "insulin_use": ("On insulin" if v else "Not on insulin") + f" - {verb} risk",
        "med_changed": ("Diabetes medications were changed" if v else "No medication change") + f" - {verb} risk",
        "diabetes_med": ("On diabetes medication" if v else "Not on diabetes medication") + f" - {verb} risk",
        "a1c_tested": ("A1C was tested" if v else "A1C was not tested") + f" - {verb} risk",
        "a1c_high": ("High A1C (poor glucose control)" if v else "A1C not high") + f" - {verb} risk",
    }
    if feature in simple:
        return simple[feature]
    if feature.startswith("diag_"):
        g = feature[5:]
        return (f"Main diagnosis is {g}" if v else f"Main diagnosis is not {g}") + f" - {verb} risk"
    if feature.startswith("discharge_"):
        g = {"home": "home", "snf": "a nursing facility", "homehealth": "home with health services",
             "other": "another setting"}[feature[10:]]
        return (f"Discharged to {g}" if v else f"Not discharged to {g}") + f" - {verb} risk"
    if feature.startswith("adm_"):
        g = feature[4:]
        return (f"{g.capitalize()} admission" if v else f"Not a(n) {g} admission") + f" - {verb} risk"
    return f"{feature} {verb} risk"


def safe_float(x) -> float:
    return float(np.nan_to_num(x))
