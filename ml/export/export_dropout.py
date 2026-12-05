"""Pack the "app" outcome model as plain numbers the server can walk without XGBoost.

Needs the checkpoint from dropout/train.py and the synthetic patients. Run from ml/:
    uv run python export/export_dropout.py

The server scores with services/api/app/inference/trees.py. Before saving, this checks
on 2,000 synthetic patients that the server's code gives the same probability AND the
same per-fact pushes as XGBoost itself (pred_contribs with approx_contribs=True).

Output (git ignores it): services/api/models/dropout/model.json
"""

import json
import sys
from pathlib import Path

import numpy as np
import xgboost as xgb

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml" / "dropout"))
sys.path.insert(0, str(ROOT / "services" / "api"))
from app.inference.trees import predict
from features import APP_FEATURES, load_patients, to_matrix

CHECKPOINT = ROOT / "ml" / "checkpoints" / "outcome_app.json"
PATIENTS = ROOT / "data" / "processed" / "synthetic_patients.csv"
RESULTS = ROOT / "ml" / "dropout" / "results" / "synthetic_pipeline.json"
OUT = ROOT / "services" / "api" / "models" / "dropout" / "model.json"
CHECK_PATIENTS = 2000
MAX_DIFFERENCE = 1e-4


def expected_value(nodes: dict, node_id: int) -> float:
    """The cover-weighted average answer of all leaves below a node."""
    node = nodes[node_id]
    if "leaf" in node:
        return node["leaf"]
    yes, no = nodes[node["yes"]], nodes[node["no"]]
    return (
        expected_value(nodes, node["yes"]) * yes["cover"]
        + expected_value(nodes, node["no"]) * no["cover"]
    ) / node["cover"]


def flatten(tree_json: dict) -> list[list[float]]:
    """One tree from XGBoost's dump -> a list of [feature, split, yes, no, value] by node id."""
    nodes, stack = {}, [tree_json]
    while stack:
        node = stack.pop()
        nodes[node["nodeid"]] = node
        stack.extend(node.get("children", []))
    rows = []
    for node_id in range(max(nodes) + 1):
        node = nodes[node_id]
        if "leaf" in node:
            rows.append([-1, 0.0, -1, -1, round(node["leaf"], 8)])
        else:
            # Training data has no blanks, so the "missing" branch is never used.
            rows.append(
                [
                    APP_FEATURES.index(node["split"]),
                    # XGBoost compares in 32-bit floats, so round the split the same way.
                    float(np.float32(node["split_condition"])),
                    node["yes"],
                    node["no"],
                    round(expected_value(nodes, node_id), 8),
                ]
            )
    return rows


def main() -> None:
    booster = xgb.Booster()
    booster.load_model(CHECKPOINT)
    booster.feature_names = APP_FEATURES
    best = int(booster.attr("best_iteration") or booster.num_boosted_rounds() - 1)
    booster = booster[: best + 1]  # keep only the trees early stopping chose

    config = json.loads(booster.save_config())
    base_score = float(config["learner"]["learner_model_param"]["base_score"].strip("[]"))
    base_margin = float(np.log(base_score / (1 - base_score)))
    trees = [flatten(json.loads(t)) for t in booster.get_dump(dump_format="json", with_stats=True)]

    rows = load_patients(PATIENTS)
    x_all = to_matrix(rows, APP_FEATURES)
    all_scores = booster.predict(xgb.DMatrix(x_all, feature_names=APP_FEATURES))
    cutoff = float(np.quantile(all_scores, 0.90))

    # Parity: same probability and same pushes as XGBoost, on a sample of patients.
    x = x_all[:CHECK_PATIENTS]
    matrix = xgb.DMatrix(x, feature_names=APP_FEATURES)
    want_scores = booster.predict(matrix)
    want_pushes = booster.predict(matrix, pred_contribs=True, approx_contribs=True)[:, :-1]
    worst_score, worst_push = 0.0, 0.0
    for row, want_score, want_push in zip(x, want_scores, want_pushes, strict=True):
        score, pushes = predict(trees, base_margin, [float(v) for v in row])
        worst_score = max(worst_score, abs(score - want_score))
        worst_push = max(worst_push, float(np.abs(np.array(pushes) - want_push).max()))
    print(f"Parity on {CHECK_PATIENTS} patients: score {worst_score:.2e}, pushes {worst_push:.2e}")
    if worst_score > MAX_DIFFERENCE or worst_push > MAX_DIFFERENCE:
        raise SystemExit("The server's tree walk disagrees with XGBoost. Nothing was saved.")

    test = json.loads(RESULTS.read_text())["app"]["test"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "version": "xgboost-outcome-app-synthetic-v1",
                "task": "dropout",
                "features": APP_FEATURES,
                "base_margin": base_margin,
                "top_10_percent_cutoff": round(cutoff, 6),
                "note": (
                    "XGBoost trained on synthetic patients whose outcomes come from our own "
                    "rule. It shows the pipeline works, not real-world accuracy."
                ),
                "test_results": {
                    k: test[k]
                    for k in ("n", "auroc", "share_of_adverse_outcomes_in_top_10_percent")
                },
                "trees": trees,
            },
            separators=(",", ":"),
        )
        + "\n"
    )
    print(
        f"{len(trees)} trees, top-10% cutoff {cutoff:.4f} -> {OUT} ({OUT.stat().st_size // 1024} KB)"
    )


if __name__ == "__main__":
    main()
