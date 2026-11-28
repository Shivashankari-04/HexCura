"""Train, compare, calibrate and save the readmission model.

Run:  python -m ml.train
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from ml import data
from ml.config import (ARTIFACT_DIR, CARD_PATH, HIGH_QUANTILE, MEDIUM_QUANTILE,
                       MODEL_PATH, RANDOM_STATE)
from ml.features import FEATURE_COLUMNS, build_matrix


def _logreg() -> Pipeline:
    return Pipeline([("scaler", StandardScaler()),
                     ("lr", LogisticRegression(max_iter=2000, class_weight="balanced", C=0.5))])


def _xgb(spw: float) -> XGBClassifier:
    return XGBClassifier(n_estimators=250, max_depth=4, learning_rate=0.05, subsample=0.85,
                         colsample_bytree=0.85, scale_pos_weight=spw, eval_metric="logloss",
                         random_state=RANDOM_STATE, n_jobs=2)


def _group_metrics(df: pd.DataFrame, p: np.ndarray, y: np.ndarray, medium: float, high: float) -> dict:
    age = df["age"].map(lambda a: int(str(a).strip("[()] ").split("-")[0]) if "-" in str(a) else 60)
    groups = {
        "gender": df["gender"],
        "race": df["race"],
        "age_band": pd.cut(age, [-1, 49, 69, 200], labels=["<50", "50-69", "70+"]).astype(str),
    }
    out: dict[str, list] = {}
    for name, col in groups.items():
        rows = []
        for val in sorted(col.unique()):
            m = (col == val).to_numpy()
            if m.sum() < 30:
                continue
            yy, pp = y[m], p[m]
            flagged = pp >= medium
            rows.append({
                "group": str(val), "n": int(m.sum()),
                "base_rate": round(float(yy.mean()), 4),
                "auroc": round(float(roc_auc_score(yy, pp)), 3) if 0 < yy.sum() < len(yy) else None,
                "high_risk_rate": round(float((pp >= high).mean()), 4),
                "recall_at_medium": round(float(flagged[yy == 1].mean()), 3) if yy.sum() else None,
                "false_positive_rate": round(float(flagged[yy == 0].mean()), 3) if (yy == 0).any() else None,
            })
        out[name] = rows
    return out


def train() -> dict:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    df = data.load_clean()
    X = build_matrix(df)
    y = df["target"].to_numpy()
    idx = np.arange(len(df))
    tr, te = train_test_split(idx, test_size=0.25, stratify=y, random_state=RANDOM_STATE)
    spw = float((y[tr] == 0).sum() / max((y[tr] == 1).sum(), 1))

    candidates = {"logreg": _logreg(), "xgb": _xgb(spw)}
    scores = {}
    for name, model in candidates.items():
        model.fit(X.iloc[tr], y[tr])
        pr = model.predict_proba(X.iloc[te])[:, 1]
        scores[name] = {"auroc": float(roc_auc_score(y[te], pr)),
                        "pr_auc": float(average_precision_score(y[te], pr))}
        print(f"[train] {name}: AUROC={scores[name]['auroc']:.3f} PR-AUC={scores[name]['pr_auc']:.3f}")
    best = max(scores, key=lambda k: scores[k]["auroc"] + scores[k]["pr_auc"])

    base = candidates[best]
    estimator = _logreg() if best == "logreg" else _xgb(spw)
    calibrated = CalibratedClassifierCV(estimator, cv=3, method="sigmoid")
    calibrated.fit(X.iloc[tr], y[tr])
    p = calibrated.predict_proba(X.iloc[te])[:, 1]

    all_p = calibrated.predict_proba(X)[:, 1]
    thresholds = {"medium": float(np.quantile(all_p, MEDIUM_QUANTILE)),
                  "high": float(np.quantile(all_p, HIGH_QUANTILE))}
    frac_pos, mean_pred = calibration_curve(y[te], p, n_bins=8, strategy="quantile")
    yt = y[te]
    metrics = {
        "auroc": round(float(roc_auc_score(yt, p)), 4),
        "pr_auc": round(float(average_precision_score(yt, p)), 4),
        "brier": round(float(brier_score_loss(yt, p)), 4),
        "base_rate": round(float(y.mean()), 4),
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "comparison": scores, "selected": best,
        "calibration": [{"predicted": round(float(a), 4), "observed": round(float(b), 4)}
                        for a, b in zip(mean_pred, frac_pos)],
        "fairness": _group_metrics(df.iloc[te].reset_index(drop=True), p, yt,
                                   thresholds["medium"], thresholds["high"]),
    }
    version = "cb-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    synthetic = not (data.RAW_CSV.exists() and (data.RAW_CSV.stat().st_size > 5_000_000))
    card = {
        "version": version, "model": best, "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "UCI Diabetes 130-US Hospitals" if not synthetic else "Synthetic (UCI-shaped) fallback",
        "target": "Readmitted within 30 days (readmitted == '<30')",
        "features": FEATURE_COLUMNS, "thresholds": thresholds, "metrics": metrics,
        "intended_use": "Decision support to prioritise follow-up. Not a diagnostic tool; "
                        "every High-risk flag requires clinician review.",
        "limitations": ["Trained on diabetic inpatients from 1999-2008 US hospitals; may not "
                        "generalise.", "Race is excluded from model inputs but is audited for equity.",
                        "Probabilities are calibrated on historical data, not prospectively validated."],
    }
    joblib.dump({"version": version, "kind": best, "base": base, "calibrated": calibrated,
                 "metrics": metrics, "thresholds": thresholds}, MODEL_PATH)
    CARD_PATH.write_text(json.dumps(card, indent=2))
    print(f"[train] saved {MODEL_PATH.name}: {version} model={best} "
          f"AUROC={metrics['auroc']} PR-AUC={metrics['pr_auc']}")
    return card


if __name__ == "__main__":
    train()
