"""Score every synthetic patient and save the top reasons, for loading into the database.

Run from the ml/ folder, after dropout/train.py:
    uv run python dropout/score_patients.py

Scoring happens here, in a batch, so that the small web server doesn't need XGBoost. Reasons
come from XGBoost's built-in SHAP values: how much each fact pushed this patient's score up.

Output (git ignores it): data/processed/risk_scores.json
"""

import json
from pathlib import Path

import numpy as np
import xgboost as xgb
from features import REASONS, WEEKLY_FEATURES, load_patients, reason_is_true, to_matrix

ROOT = Path(__file__).resolve().parents[2]
PATIENTS = ROOT / "data" / "processed" / "synthetic_patients.csv"
MODEL = ROOT / "ml" / "checkpoints" / "outcome_weekly.json"
OUT = ROOT / "data" / "processed" / "risk_scores.json"
TOP_REASONS = 3


def main() -> None:
    rows = load_patients(PATIENTS)
    x = to_matrix(rows, WEEKLY_FEATURES)
    booster = xgb.Booster()
    booster.load_model(MODEL)
    matrix = xgb.DMatrix(x, feature_names=WEEKLY_FEATURES)
    scores = booster.predict(matrix)
    # One row per patient, one column per fact, plus a final column for the base value.
    contributions = booster.predict(matrix, pred_contribs=True)[:, :-1]

    entries = []
    for row, values, score, pushes in zip(rows, x, scores, contributions, strict=True):
        reasons = [
            REASONS[WEEKLY_FEATURES[i]]
            for i in np.argsort(-pushes)
            if pushes[i] > 0 and reason_is_true(WEEKLY_FEATURES[i], values[i])
        ][:TOP_REASONS]
        entries.append(
            {
                "patient_id": row["patient_id"],
                "risk_score": round(float(score), 4),
                "reasons": reasons,
            }
        )
    OUT.write_text(json.dumps(entries) + "\n")
    print(f"Scored {len(entries)} patients -> {OUT}")
    print("Highest:", max(entries, key=lambda e: e["risk_score"]))


if __name__ == "__main__":
    main()
