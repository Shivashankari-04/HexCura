"""Runtime scoring + explanation. Loaded once by the backend."""
from __future__ import annotations

import os
import threading
from typing import Any

import joblib
import numpy as np
import pandas as pd

from ml.config import MODEL_PATH
from ml.features import FEATURE_COLUMNS, build_matrix, describe

_lock = threading.Lock()
_model: "RiskModel | None" = None


class RiskModel:
    def __init__(self, art: dict[str, Any]):
        self.art = art
        self.version: str = art["version"]
        self.kind: str = art["kind"]
        self.base = art["base"]
        self.calibrated = art["calibrated"]
        self.metrics: dict = art["metrics"]
        self.thresholds = dict(art["thresholds"])
        if os.getenv("TIER_MEDIUM"):
            self.thresholds["medium"] = float(os.environ["TIER_MEDIUM"])
        if os.getenv("TIER_HIGH"):
            self.thresholds["high"] = float(os.environ["TIER_HIGH"])
        self._explainer = None

    # ---- scoring -------------------------------------------------------
    def tier(self, p: float) -> str:
        if p >= self.thresholds["high"]:
            return "High"
        if p >= self.thresholds["medium"]:
            return "Medium"
        return "Low"

    def _probs(self, X: pd.DataFrame):
        mean = self.calibrated.predict_proba(X)[:, 1]
        members = np.vstack([c.predict_proba(X)[:, 1] for c in self.calibrated.calibrated_classifiers_])
        sd = members.std(axis=0)
        return mean, sd

    def _contribs(self, X: pd.DataFrame) -> np.ndarray:
        if self.kind == "logreg":
            scaler, lr = self.base.named_steps["scaler"], self.base.named_steps["lr"]
            return scaler.transform(X) * lr.coef_[0]
        if self._explainer is None:
            import shap

            self._explainer = shap.TreeExplainer(self.base)
        sv = self._explainer.shap_values(X)
        return np.asarray(sv[1] if isinstance(sv, list) else sv)

    def score_matrix(self, X: pd.DataFrame, top_k: int = 5) -> list[dict]:
        X = X[FEATURE_COLUMNS]
        mean, sd = self._probs(X)
        contribs = self._contribs(X)
        out = []
        for i in range(len(X)):
            p = float(mean[i])
            row = X.iloc[i]
            order = np.argsort(-np.abs(contribs[i]))[:top_k]
            drivers = [
                {
                    "feature": FEATURE_COLUMNS[j],
                    "value": float(row.iloc[j]),
                    "contribution": round(float(contribs[i][j]), 4),
                    "direction": "up" if contribs[i][j] > 0 else "down",
                    "text": describe(FEATURE_COLUMNS[j], float(row.iloc[j]), float(contribs[i][j])),
                }
                for j in order
            ]
            half = 1.96 * float(sd[i]) + 0.01
            out.append({
                "score": round(p, 4),
                "ci_low": round(max(0.0, p - half), 4),
                "ci_high": round(min(1.0, p + half), 4),
                "tier": self.tier(p),
                "drivers": drivers,
                "model_version": self.version,
            })
        return out

    def score_raw(self, raw: pd.DataFrame, top_k: int = 5) -> list[dict]:
        return self.score_matrix(build_matrix(raw), top_k)


def get_model() -> RiskModel:
    global _model
    with _lock:
        if _model is None:
            if not MODEL_PATH.exists():
                from ml.train import train

                train()
            _model = RiskModel(joblib.load(MODEL_PATH))
        return _model
