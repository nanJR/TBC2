"""Generate fake (synthetic) TB patients for the adverse-outcome model and the dashboard.

Run from the repo root:
    python data/synthetic/generate_patients.py --n 50000
    python data/synthetic/generate_patients.py --n 50000 --rates karnataka

Output: data/processed/synthetic_patients.csv  (git ignores this folder)

IMPORTANT, read before using the results anywhere:
- Every person here is made up. No real patient data is used.
- Overall outcome rates and some patient characteristics are real, cited figures. How strongly
  each factor changes a person's risk comes from small studies or is our own guess. Each value
  below says which it is.
- A patient's outcome is decided by OUR OWN rule. So a model trained on this data can only learn
  our rule back. Its accuracy shows the pipeline works; it is NOT evidence of real-world
  performance.

Only the Python standard library is used, so this runs anywhere without installs.
"""

import argparse
import csv
import math
import random
from pathlib import Path

# India TB Report 2024 = "ITR". Page numbers are PDF pages. See data/README.md.
# ---------------------------------------------------------------------------
# Outcome rates, drug-sensitive TB, 2022 cohort (ITR annexure 3.3, pp. 222-223).
# "failed" adds treatment failure and regimen change.
# ---------------------------------------------------------------------------
OUTCOME_RATES = {
    "india": {"died": 0.036, "lost_to_follow_up": 0.021, "failed": 0.019},
    "karnataka": {"died": 0.067, "lost_to_follow_up": 0.021, "failed": 0.030},
}

# ---------------------------------------------------------------------------
# How common each characteristic is. CITED, DERIVED from cited counts, or PLACEHOLDER.
# ---------------------------------------------------------------------------
PARAMS = {
    "share_male": 0.61,  # CITED: ITR p. 57, notified drug-sensitive patients
    "share_alcohol_use": 0.071,  # CITED: ITR section 7.6, of those screened (studies: 20-31%)
    "share_tobacco_use": 0.11,  # CITED: ITR section 7.7, of those screened
    "share_diabetes": 0.077,  # CITED: ITR section 7.8, of those screened
    "share_hiv": 0.015,  # DERIVED: 37,600 HIV-positive (ITR Table 7.2) of 25.5 lakh notified
    "share_drug_resistant": 0.025,  # DERIVED: 63,929 MDR/RR (ITR p. 58) of 25.5 lakh notified
    "share_private_sector": 0.33,  # CITED: summaries of ITR, 8.4 of 25.5 lakh notified in 2023
    "share_underweight": 0.35,  # PLACEHOLDER: ITR gives no usable share
    "share_previously_treated": 0.15,  # PLACEHOLDER
    "share_has_phone": 0.80,  # PLACEHOLDER
    "share_side_effects": 0.25,  # PLACEHOLDER: review reports 17-36% citing them for non-adherence
    "share_depression": 0.23,  # PLACEHOLDER: 23.3% among non-adherent patients, one review
    "share_work_conflict": 0.14,  # PLACEHOLDER: 13.9% among non-adherent patients, one review
    "share_migrant": 0.10,  # PLACEHOLDER
    "share_poor_tb_understanding": 0.25,  # PLACEHOLDER
    "share_low_education": 0.30,  # PLACEHOLDER
    "share_low_provider_support": 0.20,  # PLACEHOLDER
    "share_medicine_stockout": 0.05,  # PLACEHOLDER
    "share_poor_contact_details": 0.10,  # PLACEHOLDER
    "share_high_volume_centre": 0.30,  # PLACEHOLDER
    "share_nutrition_payment_delayed": 0.20,  # PLACEHOLDER
    "share_home_visit_done": 0.60,  # PLACEHOLDER
}

# ---------------------------------------------------------------------------
# How much each factor raises the odds of an outcome, on the log-odds scale.
# log(x) = adjusted odds ratio x from the 2025 India review (doi:10.1186/s12913-025-12967-4).
# Those odds ratios measured non-adherence, and are used here as a rough stand-in for loss to
# follow-up. Plain numbers are OUR OWN GUESSES, so that the model has a pattern to find.
# ---------------------------------------------------------------------------
LOST_EFFECTS = {
    "work_conflict": math.log(3.22),
    "side_effects": math.log(2.55),
    "poor_tb_understanding": math.log(1.88),
    "low_provider_support": math.log(1.73),
    "alcohol_use": math.log(1.72),
    "low_education": math.log(1.40),
    # DERIVED: 10% lost on the shorter MDR/RR regimen (ITR p. 58), against 2.1% overall.
    "drug_resistant": math.log((0.10 / 0.90) / (0.021 / 0.979)),
    "migrant": 0.6,
    "depression": 0.5,
    "medicine_stockout": 0.5,
    "nutrition_payment_delayed": 0.3,
    "poor_contact_details": 0.4,
    "high_volume_centre": 0.2,
    "no_phone": 0.2,
    "no_home_visit": 0.3,
    "previously_treated": 0.3,
    "far_from_clinic": 0.3,
}
DIED_EFFECTS = {
    # DERIVED: 10% died on the shorter MDR/RR regimen (ITR p. 58), against 3.6% overall.
    "drug_resistant": math.log((0.10 / 0.90) / (0.036 / 0.964)),
    "hiv": 1.2,
    "over_60": 0.9,
    "underweight": 0.8,
    "diabetes": 0.5,
    "alcohol_use": 0.3,
    "tobacco_use": 0.3,
    "previously_treated": 0.4,
    "no_home_visit": 0.2,
}
FAILED_EFFECTS = {
    "drug_resistant": 1.0,
    "previously_treated": 0.7,
    "diabetes": 0.4,
    "medicine_stockout": 0.5,
}

DISTRICTS = {
    "Bengaluru Urban": (12.97, 77.59),
    "Tumakuru": (13.34, 77.10),
    "Mysuru": (12.30, 76.64),
    "Kolar": (13.14, 78.13),
    "Chikkaballapur": (13.43, 77.73),
}

YES_NO_FIELDS = [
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

FIELDS = [
    "patient_id",
    "age",
    "sex",
    "district",
    "lat",
    "lon",
    "sector",
    "distance_to_clinic_km",
    "regimen",
    "days_on_treatment",
    "doses_missed_last_4_weeks",
    *YES_NO_FIELDS,
    "outcome",
    "adverse_outcome",
]


def chance(rng: random.Random, p: float) -> int:
    """Return 1 with probability p, else 0 (like flipping a weighted coin)."""
    return 1 if rng.random() < p else 0


def squash(x: float) -> float:
    """Turn any number into a probability between 0 and 1."""
    return 1 / (1 + math.exp(-x))


def facts_for_rule(p: dict) -> dict:
    """The yes/no facts the outcome rule looks at."""
    return {
        **{name: p[name] for name in YES_NO_FIELDS},
        "drug_resistant": int(p["regimen"] == "drug-resistant"),
        "over_60": int(p["age"] > 60),
        "far_from_clinic": int(p["distance_to_clinic_km"] > 10),
        "no_phone": 1 - p["has_phone"],
        "no_home_visit": 1 - p["home_visit_done"],
    }


def points(facts: dict, effects: dict) -> float:
    return sum(weight * facts[name] for name, weight in effects.items())


def find_base(scores: list[float], target: float) -> float:
    """Find the starting log-odds that makes the average probability equal `target`.

    This is how real rates are matched: each factor can raise a person's risk, while the
    whole group still ends up at the published rate. Each step halves the search range.
    """
    low, high = -20.0, 5.0
    for _ in range(50):
        middle = (low + high) / 2
        average = sum(squash(middle + s) for s in scores) / len(scores)
        low, high = (middle, high) if average < target else (low, middle)
    return (low + high) / 2


def make_patient(i: int, rng: random.Random) -> dict:
    district = rng.choice(list(DISTRICTS))
    lat, lon = DISTRICTS[district]
    drug_resistant = chance(rng, PARAMS["share_drug_resistant"])
    regimen = "drug-resistant" if drug_resistant else "drug-sensitive"

    patient = {
        "patient_id": f"SYN-{i:05d}",
        # The model and the app are for ages 15 and over. The age shape is a PLACEHOLDER.
        "age": max(15, min(85, round(rng.gauss(40, 15)))),
        "sex": "M" if chance(rng, PARAMS["share_male"]) else "F",
        "district": district,
        # Spread patients a little around the district centre.
        "lat": round(lat + rng.uniform(-0.15, 0.15), 4),
        "lon": round(lon + rng.uniform(-0.15, 0.15), 4),
        "sector": "private" if chance(rng, PARAMS["share_private_sector"]) else "public",
        "distance_to_clinic_km": round(rng.expovariate(1 / 6), 1),  # most live close, a few far
        "regimen": regimen,
        # Drug-sensitive treatment is about 6 months; drug-resistant is longer.
        "days_on_treatment": rng.randint(1, 180 if regimen == "drug-sensitive" else 540),
    }
    for name in YES_NO_FIELDS:
        patient[name] = chance(rng, PARAMS[f"share_{name}"])
    return patient


def add_outcomes(patients: list[dict], rates: dict, rng: random.Random) -> None:
    """Decide each patient's outcome with our rule, then the doses they have missed so far."""
    facts = [facts_for_rule(p) for p in patients]
    rules = {
        "died": DIED_EFFECTS,
        "lost_to_follow_up": LOST_EFFECTS,
        "failed": FAILED_EFFECTS,
    }
    scores = {o: [points(f, effects) for f in facts] for o, effects in rules.items()}
    bases = {o: find_base(scores[o], rates[o]) for o in rules}

    for i, patient in enumerate(patients):
        roll = rng.random()
        outcome = "treatment_success"
        total = 0.0
        for name in rules:
            total += squash(bases[name] + scores[name][i])
            if roll < total:
                outcome = name
                break
        patient["outcome"] = outcome
        patient["adverse_outcome"] = int(outcome != "treatment_success")
        # Missed doses come before dropping out, so they rise with the same risk factors,
        # and more steeply for people who do go on to be lost.
        usual = 0.6 + 0.5 * scores["lost_to_follow_up"][i]
        if outcome == "lost_to_follow_up":
            usual += 3
        patient["doses_missed_last_4_weeks"] = min(28, int(rng.expovariate(1 / max(usual, 0.2))))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--n", type=int, default=5000, help="how many patients to make")
    parser.add_argument("--seed", type=int, default=42, help="same seed = same patients")
    parser.add_argument("--rates", choices=list(OUTCOME_RATES), default="india")
    parser.add_argument("--out", type=Path, default=Path("data/processed/synthetic_patients.csv"))
    args = parser.parse_args()

    rng = random.Random(args.seed)
    patients = [make_patient(i, rng) for i in range(1, args.n + 1)]
    add_outcomes(patients, OUTCOME_RATES[args.rates], rng)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(patients)

    print(f"Wrote {len(patients)} patients to {args.out}. Rates, made vs {args.rates} target:")
    for name, target in OUTCOME_RATES[args.rates].items():
        made = sum(p["outcome"] == name for p in patients) / len(patients)
        print(f"  {name}: {made:.3f} vs {target:.3f}")


if __name__ == "__main__":
    main()
