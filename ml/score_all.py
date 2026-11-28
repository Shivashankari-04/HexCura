"""Score every cleaned patient and write ml/artifacts/scores.csv.

Run:  python -m ml.score_all
"""
import json

import pandas as pd

from ml import data
from ml.config import ARTIFACT_DIR
from ml.inference import get_model


def main() -> pd.DataFrame:
    df = data.load_clean()
    results = get_model().score_raw(df, top_k=5)
    out = pd.DataFrame({
        "patient_nbr": df["patient_nbr"],
        "score": [r["score"] for r in results],
        "tier": [r["tier"] for r in results],
        "top_drivers": [json.dumps([d["text"] for d in r["drivers"]]) for r in results],
    })
    path = ARTIFACT_DIR / "scores.csv"
    out.to_csv(path, index=False)
    print(f"[score_all] {len(out)} patients scored -> {path}\n{out['tier'].value_counts().to_string()}")
    return out


if __name__ == "__main__":
    main()
