"""Train the adverse-outcome model on synthetic patients and report how it did.

First make the patients, from the repo root:
    python data/synthetic/generate_patients.py --n 50000
Then, from the ml/ folder:
    uv run python dropout/train.py

"Adverse outcome" means the patient died, was lost to follow-up or failed treatment. We predict
all three, because in the India TB Report more patients die than are lost to follow-up.

Three models are trained:
- start: what's known on the first day of treatment (as India's PATO tool does).
- weekly: the same, plus doses missed so far and how long they've been on treatment.
- app: the weekly model, but only with the 11 facts the web app records about a patient.
  export/export_dropout.py packs it for the server.

These outcomes are rare (about 8%), so a model can look accurate by predicting that everybody
does well. So we also report precision-recall and how many cases are in the top 10% of scores,
which matches the real question: who should a limited team visit first?

THE NUMBERS ONLY SHOW THE PIPELINE WORKS. The model is learning back a rule we wrote ourselves.
Never report them as real-world performance.

Output: checkpoints/outcome_<name>.json (git ignores it), dropout/results/synthetic_pipeline.json
"""

import json
from pathlib import Path

import numpy as np
import xgboost as xgb
from features import APP_FEATURES, START_FEATURES, WEEKLY_FEATURES, load_patients, to_matrix
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
PATIENTS = ROOT / "data" / "processed" / "synthetic_patients.csv"
CHECKPOINT_DIR = ROOT / "ml" / "checkpoints"
RESULTS = Path(__file__).resolve().parent / "results" / "synthetic_pipeline.json"
TOP_SHARE = 0.10


def split_by_patient(n: int, seed: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """70% train, 15% val, 15% test. Each row is one patient, so none can be in two splits."""
    order = np.random.default_rng(seed).permutation(n)
    a, b = int(n * 0.70), int(n * 0.85)
    return order[:a], order[a:b], order[b:]


def scores_report(labels: np.ndarray, scores: np.ndarray, outcomes: np.ndarray) -> dict:
    top = np.argsort(-scores)[: int(len(scores) * TOP_SHARE)]
    result = {
        "n": len(labels),
        "adverse_rate": round(float(labels.mean()), 4),
        "auroc": round(float(roc_auc_score(labels, scores)), 4),
        "average_precision": round(float(average_precision_score(labels, scores)), 4),
        "share_of_adverse_outcomes_in_top_10_percent": round(
            float(labels[top].sum() / labels.sum()), 4
        ),
        "precision_in_top_10_percent": round(float(labels[top].mean()), 4),
    }
    # How well does the same score find each kind of bad outcome?
    for kind in ("died", "lost_to_follow_up", "failed"):
        is_kind = outcomes == kind
        keep = is_kind | (labels == 0)
        result[f"auroc_{kind}"] = round(float(roc_auc_score(is_kind[keep], scores[keep])), 4)
    return result


def main() -> None:
    rows = load_patients(PATIENTS)
    labels = np.array([int(r["adverse_outcome"]) for r in rows])
    outcomes = np.array([r["outcome"] for r in rows])
    resistant = np.array([r["regimen"] == "drug-resistant" for r in rows])
    train, val, test = split_by_patient(len(rows))
    CHECKPOINT_DIR.mkdir(exist_ok=True)

    results = {
        "warning": "Synthetic data with a rule we wrote. This only shows the pipeline works.",
        "patients": len(rows),
    }
    for name, features in (
        ("start", START_FEATURES),
        ("weekly", WEEKLY_FEATURES),
        ("app", APP_FEATURES),
    ):
        x = to_matrix(rows, features)
        model = xgb.XGBClassifier(
            n_estimators=500,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            eval_metric="aucpr",
            early_stopping_rounds=30,
            tree_method="hist",
            random_state=0,
        )
        model.fit(x[train], labels[train], eval_set=[(x[val], labels[val])], verbose=False)
        model.save_model(CHECKPOINT_DIR / f"outcome_{name}.json")

        # Test is scored once, after training has stopped.
        scores = model.predict_proba(x[test])[:, 1]
        results[name] = {
            "features": features,
            "test": scores_report(labels[test], scores, outcomes[test]),
        }
        in_test = resistant[test]
        if labels[test][in_test].sum() > 0:
            results[name]["test_drug_resistant_only"] = {
                "n": int(in_test.sum()),
                "adverse_rate": round(float(labels[test][in_test].mean()), 4),
                "auroc": round(float(roc_auc_score(labels[test][in_test], scores[in_test])), 4),
            }

    RESULTS.parent.mkdir(exist_ok=True)
    RESULTS.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    print("Reminder: this only shows the pipeline works. The data and its rule are made up.")


if __name__ == "__main__":
    main()
