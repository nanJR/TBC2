"""Compare the weekly outcome model with simpler ways of choosing whom to follow up.

Run after dropout/train.py, from the ml/ folder:
    uv run python dropout/compare_baselines.py

Same patients, same test split and same features as train.py. Three ways to rank patients:
- XGBoost (the weekly model train.py saved),
- logistic regression on the same features (a straight-line model, the usual baseline),
- the missed-dose rule: rank by doses missed in the last 4 weeks. The synthetic data keeps
  only that count, not the order of the missed days, so the real ladder ("call after 3 days
  in a row, visit after 7") can't be replayed exactly; ">= 3 missed doses" stands in for it.

For each, the share of bad outcomes caught in the top 20% of the list (who a limited team
would visit), and the AUROC. Then the features that move the XGBoost score most, by mean
absolute SHAP value (XGBoost works these out itself with pred_contribs).

THE NUMBERS ONLY SHOW THE PIPELINE WORKS. The labels come from a rule we wrote.

Output: dropout/results/baselines.json
"""

import json
from pathlib import Path

import numpy as np
import xgboost as xgb
from features import WEEKLY_FEATURES, load_patients, to_matrix
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from train import CHECKPOINT_DIR, PATIENTS, split_by_patient

RESULTS = Path(__file__).resolve().parent / "results" / "baselines.json"
TOP_SHARE = 0.20
RULE_MISSED = 3


def caught_in_top(labels: np.ndarray, scores: np.ndarray, share: float = TOP_SHARE) -> float:
    """Share of all bad outcomes that are in the top `share` of the list."""
    # A tiny random nudge breaks ties fairly (many patients share the same missed-dose count).
    nudge = np.random.default_rng(0).uniform(0, 1e-6, len(scores))
    top = np.argsort(-(scores + nudge))[: int(len(scores) * share)]
    return round(float(labels[top].sum() / labels.sum()), 4)


def main() -> None:
    rows = load_patients(PATIENTS)
    labels = np.array([int(r["adverse_outcome"]) for r in rows])
    train, _, test = split_by_patient(len(rows))
    x = to_matrix(rows, WEEKLY_FEATURES)

    model = xgb.XGBClassifier()
    model.load_model(CHECKPOINT_DIR / "outcome_weekly.json")
    xgb_scores = model.predict_proba(x[test])[:, 1]

    linear = make_pipeline(
        StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced")
    )
    linear.fit(x[train], labels[train])
    lr_scores = linear.predict_proba(x[test])[:, 1]

    missed = x[test][:, WEEKLY_FEATURES.index("doses_missed_last_4_weeks")]
    flagged = missed >= RULE_MISSED

    y = labels[test]
    results = {
        "warning": "Synthetic data with a rule we wrote. This only shows the pipeline works.",
        "test_patients": len(y),
        "bad_outcomes_in_test": int(y.sum()),
        "top_share": TOP_SHARE,
        "xgboost_weekly": {
            "auroc": round(float(roc_auc_score(y, xgb_scores)), 4),
            "caught_in_top_20_percent": caught_in_top(y, xgb_scores),
        },
        "logistic_regression": {
            "auroc": round(float(roc_auc_score(y, lr_scores)), 4),
            "caught_in_top_20_percent": caught_in_top(y, lr_scores),
        },
        "missed_dose_rule": {
            "auroc": round(float(roc_auc_score(y, missed)), 4),
            "caught_in_top_20_percent": caught_in_top(y, missed),
            f"flagged_at_{RULE_MISSED}_or_more_missed": {
                "share_of_patients_flagged": round(float(flagged.mean()), 4),
                "share_of_bad_outcomes_caught": round(float(y[flagged].sum() / y.sum()), 4),
            },
        },
    }

    # Mean |SHAP| per feature on the test patients: how much each one moves the score.
    contributions = model.get_booster().predict(xgb.DMatrix(x[test]), pred_contribs=True)[:, :-1]
    importance = np.abs(contributions).mean(axis=0)
    order = np.argsort(-importance)
    results["top_shap_features"] = [
        {"feature": WEEKLY_FEATURES[i], "mean_abs_shap": round(float(importance[i]), 4)}
        for i in order[:5]
    ]

    RESULTS.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    print("Reminder: this only shows the pipeline works. The data and its rule are made up.")


if __name__ == "__main__":
    main()
