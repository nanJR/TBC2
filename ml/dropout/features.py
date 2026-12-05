"""Which patient facts the outcome model sees, and how to say each one in plain words."""

import csv
from pathlib import Path

import numpy as np

_YES_NO = [
    "alcohol_use",
    "tobacco_use",
    "diabetes",
    "hiv",
    "underweight",
    "previously_treated",
    "has_phone",
    "side_effects",
    "depression",
    "work_conflict",
    "migrant",
    "poor_tb_understanding",
    "low_education",
    "low_provider_support",
    "medicine_stockout",
    "poor_contact_details",
    "high_volume_centre",
    "nutrition_payment_delayed",
    "home_visit_done",
]
START_FEATURES = [
    "age",
    "is_male",
    "is_private_sector",
    "is_drug_resistant",
    "distance_to_clinic_km",
    *_YES_NO,
]
WEEKLY_FEATURES = [*START_FEATURES, "doses_missed_last_4_weeks", "days_on_treatment"]
# Only the facts the web app's patient records hold, so the app can score its own patients
# (services/api/app/inference/dropout.py maps each one from a Patient).
APP_FEATURES = [
    "age",
    "is_male",
    "is_drug_resistant",
    "distance_to_clinic_km",
    "alcohol_use",
    "underweight",
    "previously_treated",
    "has_phone",
    "side_effects",
    "doses_missed_last_4_weeks",
    "days_on_treatment",
]

# What a health worker sees as the reason. Facts that aren't listed (such as sex) are never
# shown as a reason, because they aren't something a person could act on.
REASONS = {
    "age": "over 60",
    "is_drug_resistant": "drug-resistant TB",
    "distance_to_clinic_km": "lives far from the clinic",
    "alcohol_use": "alcohol use",
    "tobacco_use": "tobacco use",
    "diabetes": "diabetes",
    "hiv": "HIV",
    "underweight": "underweight (BMI under 18.5)",
    "previously_treated": "treated for TB before",
    "has_phone": "no phone for reminders",
    "side_effects": "side effects from the medicine",
    "depression": "signs of depression",
    "work_conflict": "work conflicts with treatment",
    "migrant": "moves for work",
    "poor_tb_understanding": "limited understanding of TB treatment",
    "low_education": "limited formal education",
    "low_provider_support": "little support from health staff",
    "medicine_stockout": "medicine was out of stock",
    "poor_contact_details": "unclear contact details",
    "high_volume_centre": "attends a very busy centre",
    "nutrition_payment_delayed": "nutrition payment delayed",
    "home_visit_done": "no home visit yet",
    "doses_missed_last_4_weeks": "missed doses recently",
}

# For these two, the risky side is NOT having it.
_RISKY_WHEN_ABSENT = {"has_phone", "home_visit_done"}


def reason_is_true(name: str, value: float) -> bool:
    """Is this reason actually true of the patient?

    A model can give a small push from a fact that doesn't apply, and "alcohol use" must never
    be shown for someone who doesn't drink.
    """
    if name not in REASONS:
        return False
    if name == "age":
        return value > 60
    if name == "distance_to_clinic_km":
        return value > 10
    if name in _RISKY_WHEN_ABSENT:
        return value == 0
    return value > 0


def load_patients(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _value(row: dict, name: str) -> float:
    if name == "is_male":
        return float(row["sex"] == "M")
    if name == "is_private_sector":
        return float(row["sector"] == "private")
    if name == "is_drug_resistant":
        return float(row["regimen"] == "drug-resistant")
    return float(row[name])


def to_matrix(rows: list[dict], features: list[str]) -> np.ndarray:
    return np.array([[_value(r, f) for f in features] for r in rows], dtype=np.float32)
