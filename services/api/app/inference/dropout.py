"""Score a patient's risk of a bad treatment outcome with the model from ml/dropout.

The model is XGBoost: a few hundred small decision trees whose answers are added up.
ml/export/export_dropout.py writes the trees into MODEL_DIR/dropout/model.json as plain
numbers, so the server walks them itself (app/inference/trees.py) and doesn't need the
XGBoost library.

Reasons: while walking each tree, every split moves the score up or down a little. Adding
up those moves per fact shows which facts pushed this patient's score up the most. This is
the quick version of SHAP that XGBoost itself offers ("approximate contributions", also
called Saabas). The export script checks that our numbers match XGBoost's.

IMPORTANT: the model was trained on synthetic patients whose outcomes come from our own
rule. It shows the pipeline works, not that the risk is real. So results stay is_mock.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from app.config import settings
from app.inference.trees import predict
from app.schemas import Patient

# What each fact is called in the model, and how to read it from a Patient.
FEATURES = {
    "age": lambda p: float(p.age),
    "is_male": lambda p: float(p.sex == "M"),
    "is_drug_resistant": lambda p: float(p.regimen == "drug-resistant"),
    "distance_to_clinic_km": lambda p: float(p.distance_to_clinic_km),
    "alcohol_use": lambda p: float(p.alcohol_use),
    "underweight": lambda p: float(p.undernourished),
    "previously_treated": lambda p: float(p.previously_treated),
    "has_phone": lambda p: float(p.has_phone),
    "side_effects": lambda p: float(p.side_effect_reported),
    "doses_missed_last_4_weeks": lambda p: float(p.doses_missed_last_4_weeks),
    "days_on_treatment": lambda p: float(p.days_on_treatment),
}


def reason_for(name: str, p: Patient) -> str | None:
    """The reason a health worker sees, or None if the fact isn't true of this patient.

    A model can give a small push from a fact that doesn't apply ("alcohol use" for
    someone who doesn't drink), so each reason is checked against the patient first.
    Sex and days on treatment are never shown: nobody can act on them.
    """
    if name == "age" and p.age > 60:
        return f"aged {p.age}"
    if name == "is_drug_resistant" and p.regimen == "drug-resistant":
        return "drug-resistant TB"
    if name == "distance_to_clinic_km" and p.distance_to_clinic_km > 10:
        return f"lives {p.distance_to_clinic_km:g} km from clinic"
    if name == "alcohol_use" and p.alcohol_use:
        return "alcohol use"
    if name == "underweight" and p.undernourished:
        return "undernourished"
    if name == "previously_treated" and p.previously_treated:
        return "treated for TB before"
    if name == "has_phone" and not p.has_phone:
        return "no phone for reminders"
    if name == "side_effects" and p.side_effect_reported:
        return "reported a side effect"
    if name == "doses_missed_last_4_weeks" and p.doses_missed_last_4_weeks > 0:
        return f"missed {p.doses_missed_last_4_weeks} of 28 doses"
    return None


@dataclass(frozen=True)
class OutcomeModel:
    version: str
    features: list[str]
    base_margin: float  # the starting point, before any tree, on the log-odds scale
    # Each tree is a list of nodes: [feature index (-1 for a leaf), split value, yes, no, value].
    # For a leaf, value is its answer; for a split, the average answer below it.
    trees: list[list[list[float]]]
    top_10_percent_cutoff: float  # the score that puts a patient in the top 10%
    note: str


@lru_cache
def get_outcome_model() -> OutcomeModel | None:
    """Load the model once. None if its file isn't there (the rule-based stand-in is used)."""
    path = Path(settings.model_dir) / "dropout" / "model.json"
    if not path.exists():
        return None
    meta = json.loads(path.read_text())
    return OutcomeModel(
        version=meta["version"],
        features=meta["features"],
        base_margin=float(meta["base_margin"]),
        trees=meta["trees"],
        top_10_percent_cutoff=float(meta["top_10_percent_cutoff"]),
        note=meta["note"],
    )


def stretch(score: float, cutoff: float, high: float) -> float:
    """Rescale so the top-10% cutoff lands on the app's "high risk" line.

    The model's own probabilities are small (about 8% of patients have a bad outcome), so
    they are stretched like the screening scores are: below the cutoff from 0 up to `high`,
    above it from `high` up to 1. The order of patients doesn't change.
    """
    if score <= cutoff:
        return high * score / cutoff
    return high + (1 - high) * (score - cutoff) / (1 - cutoff)


def score_patient(p: Patient, high: float) -> tuple[float, list[str], str] | None:
    """Risk score (0-1), reasons (biggest push first) and model version. None without a model."""
    model = get_outcome_model()
    if model is None:
        return None
    # Round to 32-bit floats, as XGBoost does, so values right on a split go the same way.
    x = [float(np.float32(FEATURES[name](p))) for name in model.features]
    probability, pushes = predict(model.trees, model.base_margin, x)
    ranked = sorted(range(len(pushes)), key=lambda i: -pushes[i])
    reasons = [
        reason
        for i in ranked
        if pushes[i] > 0 and (reason := reason_for(model.features[i], p)) is not None
    ]
    risk = stretch(probability, model.top_10_percent_cutoff, high)
    return risk, reasons, model.version
